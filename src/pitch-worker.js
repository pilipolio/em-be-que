// SwiftF0 in a worker, from the files of scripts/prepare_pitch.py in ./pitch/.
// The windowing, the silence gate and the loudness follow swift_f0/core.py 0.3.0 (detect and PitchStream).
const HOP = 256;
const LOOKAHEAD_FRAMES = 10;
const LEFT_FRAMES = 11;
const WINDOW_FRAMES = 1875;
const SILENCE_PEAK = 1e-3;
const MODEL_FMIN = 46.875;
const MODEL_FMAX = 2093.75;

let ort;
let loading;
let session;
let queue = Promise.resolve();
let stream = null;

async function load() {
  ort = await import("./pitch/ort.wasm.min.mjs");
  ort.env.wasm.wasmPaths = new URL("./pitch/", import.meta.url).href;
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.proxy = false;
  ort.env.logLevel = "error";
  const started = performance.now();
  const model = await fetch(new URL("./pitch/model.onnx", import.meta.url));
  if (!model.ok) throw new Error("Pitch model unavailable");
  const created = await ort.InferenceSession.create(await model.arrayBuffer(), { executionProviders: ["wasm"] });
  return { session: created, loadMs: performance.now() - started };
}

// One model run: pitch and confidence per 256-sample frame, the silence gate, and the loudness of the 32 ms
// around each frame (this frame's hop and the one before).
async function run(audio, fmin, fmax) {
  const scalar = (value) => new ort.Tensor("float32", new Float32Array([value]), []);
  const outputs = await session.run({
    audio: new ort.Tensor("float32", audio, [1, audio.length]),
    fmin: scalar(Math.max(MODEL_FMIN, fmin)),
    fmax: scalar(Math.min(MODEL_FMAX, fmax)),
  });
  const pitch = Float64Array.from(outputs.pitch.data);
  const confidence = Float32Array.from(outputs.confidence.data);
  const frames = confidence.length;
  const loudness = new Float32Array(frames);
  let previous = 0;
  for (let frame = 0; frame < frames; frame++) {
    const start = frame * HOP;
    const end = audio.length >= HOP ? start + HOP : audio.length;
    let peak = 0;
    let power = 0;
    for (let index = start; index < end; index++) {
      const value = audio[index];
      peak = Math.max(peak, Math.abs(value));
      power += value * value;
    }
    if (peak < SILENCE_PEAK) confidence[frame] = 0;
    loudness[frame] = 20 * Math.log10(Math.max(Math.sqrt((previous + power) / 512), 1e-7));
    previous = power;
  }
  return { pitch, confidence, loudness };
}

function slice(result, from, to) {
  return {
    pitch: result.pitch.slice(from, to),
    confidence: result.confidence.slice(from, to),
    loudness: result.loudness.slice(from, to),
  };
}

function join(parts) {
  const total = parts.reduce((count, part) => count + part.pitch.length, 0);
  const result = { pitch: new Float64Array(total), confidence: new Float32Array(total), loudness: new Float32Array(total) };
  let offset = 0;
  for (const part of parts) {
    for (const key of ["pitch", "confidence", "loudness"]) result[key].set(part[key], offset);
    offset += part.pitch.length;
  }
  return result;
}

// detect(): long audio goes through in windows that overlap by the model's reach, so the result is the same.
async function detect(signal, fmin, fmax) {
  const frames = Math.max(1, Math.floor(signal.length / HOP));
  const parts = [];
  for (let start = 0; start < frames; start += WINDOW_FRAMES) {
    const end = Math.min(start + WINDOW_FRAMES, frames);
    const left = Math.max(0, start - LEFT_FRAMES);
    const window = end < frames
      ? signal.subarray(left * HOP, (end + LOOKAHEAD_FRAMES) * HOP)
      : signal.subarray(left * HOP);
    parts.push(slice(await run(window, fmin, fmax), start - left, end - left));
  }
  return join(parts);
}

// PitchStream._emit(): a frame is final once 10 later frames exist; 11 earlier frames are kept as context.
async function emit(final) {
  const first = stream.emitted - stream.base;
  let available = Math.floor(stream.buffer.length / HOP);
  if (final && stream.base === 0 && available === 0 && stream.buffer.length) available = 1;
  let last = final ? available : available - LOOKAHEAD_FRAMES;
  let result;
  if (last > first) {
    result = slice(await run(stream.buffer, stream.fmin, stream.fmax), first, last);
  } else {
    last = first;
    result = { pitch: new Float64Array(0), confidence: new Float32Array(0), loudness: new Float32Array(0) };
  }
  const firstFrame = stream.emitted;
  stream.emitted += result.pitch.length;
  if (!final) {
    const keep = Math.max(0, stream.emitted - LEFT_FRAMES) - stream.base;
    stream.buffer = stream.buffer.slice(keep * HOP);
    stream.base += keep;
  }
  return { ...result, firstFrame };
}

function append(samples) {
  const buffer = new Float32Array(stream.buffer.length + samples.length);
  buffer.set(stream.buffer);
  buffer.set(samples, stream.buffer.length);
  stream.buffer = buffer;
}

async function handle(data) {
  if (data.type === "load") {
    loading ??= load().catch(error => {
      loading = undefined;
      throw error;
    });
    const loaded = await loading;
    session = loaded.session;
    return { type: "loaded", loadMs: loaded.loadMs };
  }
  if (!session) throw new Error("Pitch tracker not loaded");
  const started = performance.now();
  if (data.type === "detect") {
    const result = await detect(data.samples, data.fmin, data.fmax);
    return { type: "result", ...result, runMs: performance.now() - started };
  }
  if (data.type === "start") {
    stream = { fmin: data.fmin, fmax: data.fmax, buffer: new Float32Array(0), base: 0, emitted: 0, token: data.token };
    return { type: "started", token: data.token };
  }
  if (!stream || stream.token !== data.token) return { type: "frames", token: data.token, stale: true };
  if (data.type === "push") {
    append(data.samples);
    return { type: "frames", token: data.token, ...await emit(false), runMs: performance.now() - started };
  }
  if (data.type === "flush") {
    const result = await emit(true);
    stream = null;
    return { type: "frames", token: data.token, final: true, ...result, runMs: performance.now() - started };
  }
  throw new Error("Unknown request " + data.type);
}

// Requests run one at a time, in the order they arrive: a session runs one model call at a time.
self.addEventListener("message", ({ data }) => {
  queue = queue.then(() => handle(data)).then(
    (reply) => self.postMessage({ id: data.id, ...reply }),
    (error) => self.postMessage({ id: data.id, error: String(error?.message ?? error) }),
  );
});
