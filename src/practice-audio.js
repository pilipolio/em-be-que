const sampleRate = 16000;
const offlineContext = (length) => new OfflineAudioContext(1, length, sampleRate);

// YIN finds the first periodic dip. Unvoiced frames leave gaps in the curve.
function frameFrequency(samples, offset, differences) {
  const windowLength = 400;
  let energy = 0;
  for (let index = 0; index < windowLength; index++) {
    energy += samples[offset + index] ** 2;
  }
  if (energy / windowLength < 0.000016) return null;
  let sum = 0;
  for (let lag = 1; lag < differences.length; lag++) {
    let difference = 0;
    for (let index = 0; index < windowLength; index++) {
      difference += (samples[offset + index] - samples[offset + index + lag]) ** 2;
    }
    sum += difference;
    differences[lag] = sum ? difference * lag / sum : 1;
  }
  for (let lag = 23; lag < differences.length - 1; lag++) {
    if (differences[lag] >= 0.15) continue;
    while (lag < differences.length - 1 && differences[lag + 1] < differences[lag]) lag++;
    return sampleRate / lag;
  }
  return null;
}

// One reading every 15 ms (240 samples), in Hz, or null where YIN finds no pitch.
export function yinFrequencies(samples) {
  const differences = new Float32Array(230);
  const frequencies = [];
  for (let offset = 0; offset + 630 <= samples.length; offset += 240) {
    frequencies.push(frameFrequency(samples, offset, differences));
  }
  return frequencies;
}

export function pitchContour(samples) {
  const frequencies = yinFrequencies(samples);
  const voiced = frequencies.filter(value => value !== null).sort((a, b) => a - b);
  if (voiced.length < 4) return [];
  const median = voiced[Math.floor(voiced.length / 2)];
  const start = frequencies.findIndex(value => value !== null);
  let end = frequencies.length;
  while (frequencies[end - 1] === null) end--;
  return frequencies.slice(start, end).map(value => value === null ? null : 12 * Math.log2(value / median));
}

// Compare the ends of the last 300 ms only when most pitch frames are voiced.
export function endingMovement(pitch) {
  const ending = pitch.slice(-20);
  if (ending.length < 20 || ending.filter(Number.isFinite).length < 18) return null;
  function median(frames) {
    const voiced = frames.filter(Number.isFinite).sort((a, b) => a - b);
    return voiced[Math.floor(voiced.length / 2)];
  }
  return median(ending.slice(-6)) - median(ending.slice(0, 6));
}

export async function loadReference(url, syllableStart) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("Reference recording unavailable");
  const buffer = await offlineContext(1).decodeAudioData(await response.arrayBuffer());
  const samples = buffer.getChannelData(0);
  const syllable = samples.subarray(Math.round(syllableStart * sampleRate));
  return { pitch: pitchContour(samples), syllableUrl: URL.createObjectURL(waveFile(syllable)) };
}

function waveFile(samples) {
  const bytes = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(bytes);
  const writeText = (offset, value) => {
    for (let index = 0; index < value.length; index++) view.setUint8(offset + index, value.charCodeAt(index));
  };
  writeText(0, "RIFF");
  view.setUint32(4, bytes.byteLength - 8, true);
  writeText(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeText(36, "data");
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((value, index) => view.setInt16(44 + index * 2, Math.max(-1, Math.min(1, value)) * 32767, true));
  return new Blob([bytes], { type: "audio/wav" });
}

async function makeTake(chunks, inputRate) {
  const length = chunks.reduce((count, chunk) => count + chunk.length, 0);
  if (length < inputRate / 8) throw new Error("Recording too short");
  const context = offlineContext(Math.ceil(length * sampleRate / inputRate));
  const buffer = context.createBuffer(1, length, inputRate);
  const channel = buffer.getChannelData(0);
  let offset = 0;
  for (const chunk of chunks) {
    channel.set(chunk, offset);
    offset += chunk.length;
  }
  const source = context.createBufferSource();
  source.buffer = buffer;
  source.connect(context.destination);
  source.start();
  const rendered = await context.startRendering();
  const samples = rendered.getChannelData(0);
  return { samples, pitch: pitchContour(samples), url: URL.createObjectURL(waveFile(samples)) };
}

// onChunk, when given, receives each block of microphone samples at the context rate while recording.
// audio holds the getUserMedia constraints; the result also reports the track settings the device chose.
export async function startRecording({ onComplete, onError, onChunk, audio = { channelCount: 1 }, maxDuration = 3200 }) {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("Microphone unavailable");
  const context = new AudioContext();
  const inputRate = context.sampleRate;
  const chunks = [];
  let stream, microphone, processor, timeout;
  let stopped = false;
  let cancelled = false;
  function release() {
    clearTimeout(timeout);
    window.removeEventListener("pagehide", cancel);
    stream?.getTracks().forEach(track => track.stop());
    microphone?.disconnect();
    processor?.disconnect();
    if (context.state !== "closed") context.close().catch(() => {});
  }
  function cancel() {
    stopped = cancelled = true;
    release();
  }
  function stop() {
    if (stopped) return;
    stopped = true;
    processor.port.postMessage("finish");
    stream.getTracks().forEach(track => track.stop());
  }
  window.addEventListener("pagehide", cancel);
  try {
    await context.resume();
    if (cancelled) throw new Error("Recording cancelled");
    stream = await navigator.mediaDevices.getUserMedia({ audio });
    if (cancelled) throw new Error("Recording cancelled");
    await context.audioWorklet.addModule(new URL("./microphone-worklet.js", import.meta.url));
    if (cancelled) throw new Error("Recording cancelled");
    microphone = context.createMediaStreamSource(stream);
    processor = new AudioWorkletNode(context, "practice-microphone");
    processor.port.onmessage = async ({ data }) => {
      if (cancelled) return;
      if (data !== null) {
        chunks.push(data);
        onChunk?.(data, inputRate);
        return;
      }
      release();
      try {
        const take = await makeTake(chunks, inputRate);
        if (cancelled) URL.revokeObjectURL(take.url);
        else onComplete(take);
      } catch (error) {
        if (!cancelled) onError(error);
      }
    };
    processor.onprocessorerror = () => {
      cancel();
      onError(new Error("Microphone stopped"));
    };
    microphone.connect(processor);
    processor.connect(context.destination); // The worklet leaves its output silent.
    timeout = setTimeout(stop, maxDuration);
    const settings = stream.getAudioTracks()[0]?.getSettings?.() ?? {};
    return { stop, cancel, settings, inputRate };
  } catch (error) {
    cancel();
    throw error;
  }
}

let recognizer;
let pending = false;

export async function transcribe(samples, onStatus = () => {}) {
  if (pending) throw new Error("Transcription already in progress");
  if (!pitchContour(samples).length) throw new Error("No clear voice");
  recognizer ??= new Worker(new URL("./whisper-worker.js", import.meta.url), { type: "module" });
  pending = true;
  try {
    return await new Promise((resolve, reject) => {
      recognizer.onmessage = ({ data }) => {
        if (data.status) onStatus(data.status);
        else if (data.error) reject(new Error(data.error));
        else resolve(data.text);
      };
      recognizer.onerror = () => {
        recognizer.terminate();
        recognizer = null;
        reject(new Error("Whisper unavailable"));
      };
      recognizer.postMessage({ samples });
    });
  } finally {
    pending = false;
  }
}
