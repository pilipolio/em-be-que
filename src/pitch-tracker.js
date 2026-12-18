// Browser side of the melody page: the SwiftF0 worker, 16 kHz audio, and what a melody picture needs.
export const SAMPLE_RATE = 16000;
export const FRAME_SECONDS = 256 / SAMPLE_RATE;
export const VOICED = 0.5;
// Below 0.5 but still loud and next to the voice: a rough or creaky stretch (often a hỏi or ngã tone).
const ROUGH = 0.15;
const ROUGH_REACH = 4;
const ROUGH_LOUDNESS_DROP = 20;

export class PitchTracker {
  constructor() {
    this.worker = new Worker(new URL("./pitch-worker.js", import.meta.url), { type: "module" });
    this.pending = new Map();
    this.nextId = 0;
    this.token = 0;
    this.worker.onmessage = ({ data }) => {
      const request = this.pending.get(data.id);
      if (!request) return;
      this.pending.delete(data.id);
      if (data.error) request.reject(new Error(data.error));
      else request.resolve(data);
    };
    this.worker.onerror = (event) => {
      event.preventDefault?.();
      for (const request of this.pending.values()) request.reject(new Error("Pitch worker failed"));
      this.pending.clear();
    };
    this.ready = this.call({ type: "load" });
  }

  call(message, transfer = []) {
    const id = ++this.nextId;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.worker.postMessage({ ...message, id }, transfer);
    });
  }

  async detect(samples, { fmin, fmax }) {
    await this.ready;
    const copy = Float32Array.from(samples);
    return this.call({ type: "detect", samples: copy, fmin, fmax }, [copy.buffer]);
  }

  // A live stream: push 16 kHz samples; onFrames receives each final frame about 160 ms after its audio.
  async startStream({ fmin, fmax, onFrames }) {
    await this.ready;
    const token = ++this.token;
    await this.call({ type: "start", token, fmin, fmax });
    const tracker = this;
    return {
      push(samples) {
        if (token !== tracker.token || !samples.length) return;
        tracker.call({ type: "push", token, samples }, [samples.buffer]).then((reply) => {
          if (token === tracker.token && !reply.stale && reply.pitch.length) onFrames(reply);
        }, () => {});
      },
      close() {
        if (token === tracker.token) tracker.token++;
      },
    };
  }
}

// Windowed-sinc resampling of a live stream to 16 kHz. Output sample n sits at input time n / 16000, so the
// live frames line up with the frames of the whole take (resampled afterwards by the browser).
export class StreamResampler {
  constructor(inputRate, outputRate = SAMPLE_RATE) {
    this.step = inputRate / outputRate;
    this.cutoff = Math.min(1, outputRate / inputRate) * 0.92;
    this.half = Math.ceil(12 / this.cutoff);
    this.input = new Float32Array(0);
    this.base = 0; // input index of this.input[0]
    this.produced = 0;
  }

  push(chunk) {
    const input = new Float32Array(this.input.length + chunk.length);
    input.set(this.input);
    input.set(chunk, this.input.length);
    this.input = input;
    const output = [];
    for (;;) {
      const position = this.produced * this.step;
      const centre = Math.floor(position);
      if (centre + this.half >= this.base + this.input.length) break;
      let sum = 0;
      let weights = 0;
      for (let index = centre - this.half + 1; index <= centre + this.half; index++) {
        const distance = position - index;
        const weight = this.kernel(distance);
        weights += weight;
        const local = index - this.base;
        if (local >= 0) sum += this.input[local] * weight;
      }
      output.push(weights ? sum / weights : 0);
      this.produced++;
    }
    const keep = Math.floor(this.produced * this.step) - this.half - this.base;
    if (keep > 0) {
      this.input = this.input.slice(keep);
      this.base += keep;
    }
    return Float32Array.from(output);
  }

  kernel(distance) {
    const x = distance * this.cutoff;
    const sinc = x === 0 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x);
    const phase = Math.PI * distance / this.half;
    const blackman = 0.42 + 0.5 * Math.cos(phase) + 0.08 * Math.cos(2 * phase);
    return sinc * blackman;
  }
}

// The browser decodes the family clip straight to 16 kHz mono, as the pronunciation page does.
export async function decodeClip(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("Recording unavailable");
  const context = new OfflineAudioContext(1, 1, SAMPLE_RATE);
  const buffer = await context.decodeAudioData(await response.arrayBuffer());
  return buffer.getChannelData(0);
}

// The same loudness as the worker, for when only the offline pitch file is available.
export function loudnessOf(samples, frames) {
  const loudness = new Float32Array(frames);
  let previous = 0;
  for (let frame = 0; frame < frames; frame++) {
    let power = 0;
    for (let index = frame * 256; index < Math.min(samples.length, frame * 256 + 256); index++) {
      power += samples[index] ** 2;
    }
    loudness[frame] = 20 * Math.log10(Math.max(Math.sqrt((previous + power) / 512), 1e-7));
    previous = power;
  }
  return loudness;
}

export const semitones = (hz, middle) => 12 * Math.log2(hz / middle);

function median(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

// Each frame becomes voiced, rough or silent. Rough frames must be loud, close to a voiced frame,
// and within four semitones of it, so a stray reading in a breath or a consonant stays out.
// A single voiced frame with silence on both sides (16 ms) is a stray reading too. The last frame stays,
// because a live take may still continue it.
export function describe({ pitch, confidence, loudness }) {
  const count = confidence.length;
  const peak = Math.max(-120, ...loudness);
  const sure = Array.from(confidence, (value) => value >= VOICED);
  const voiced = sure.map((value, index) => value && (index === count - 1 || sure[index - 1] || sure[index + 1]));
  const frames = [];
  for (let index = 0; index < count; index++) {
    let kind = voiced[index] ? "voiced" : "silent";
    if (!voiced[index] && confidence[index] >= ROUGH && loudness[index] >= peak - ROUGH_LOUDNESS_DROP) {
      for (let distance = 1; distance <= ROUGH_REACH && kind === "silent"; distance++) {
        for (const neighbour of [index - distance, index + distance]) {
          if (neighbour >= 0 && neighbour < count && voiced[neighbour]
            && Math.abs(semitones(pitch[index], pitch[neighbour])) < 4) kind = "rough";
        }
      }
    }
    frames.push({ time: index * FRAME_SECONDS, hz: pitch[index], confidence: confidence[index], loudness: loudness[index], kind });
  }
  const sounding = frames.filter((frame) => frame.kind !== "silent");
  const middle = median(frames.filter((frame) => frame.kind === "voiced").map((frame) => Math.log2(frame.hz)));
  return {
    frames,
    peak,
    middle: middle === null ? null : 2 ** middle,
    voicedCount: frames.filter((frame) => frame.kind === "voiced").length,
    roughCount: frames.filter((frame) => frame.kind === "rough").length,
    start: sounding.length ? sounding[0].time : null,
    end: sounding.length ? sounding[sounding.length - 1].time : null,
    duration: count * FRAME_SECONDS,
  };
}

// Without a hand label, the name starts after the first pause that follows a long enough "con".
// It fails when "con" runs straight into a voiced first sound, as in "con lợn".
export function estimateNameStart(melody) {
  const runs = [];
  let open = null;
  melody.frames.forEach((frame, index) => {
    const sounding = frame.kind === "voiced";
    if (sounding && open === null) open = index;
    if (!sounding && open !== null) {
      runs.push([open, index]);
      open = null;
    }
  });
  if (open !== null) runs.push([open, melody.frames.length]);
  const merged = [];
  for (const run of runs) {
    const last = merged[merged.length - 1];
    if (last && run[0] - last[1] < 4) last[1] = run[1];
    else merged.push([...run]);
  }
  const long = merged.filter(([start, end]) => end - start >= 3);
  if (long.length < 2 || long[0][1] - long[0][0] < 6) return null;
  return Math.max(0, long[1][0] * FRAME_SECONDS - 0.03);
}

// Browser frames against the offline file of scripts/track_pitch.py: how many offline voiced frames the browser
// also finds voiced, and how many of those agree within half a semitone. A small lag search shows any offset
// left by the decoders (an AAC priming delay, for instance).
export function compareWithOffline(browser, offline, { lags = 3 } = {}) {
  let best = null;
  for (let lag = -lags; lag <= lags; lag++) {
    let offlineVoiced = 0;
    let found = 0;
    let close = 0;
    let extra = 0;
    const errors = [];
    offline.hz.forEach((hz, index) => {
      const other = index + lag;
      const inside = other >= 0 && other < browser.confidence.length;
      const browserVoiced = inside && browser.confidence[other] >= VOICED;
      if (offline.confidence[index] < VOICED) {
        if (browserVoiced) extra++;
        return;
      }
      offlineVoiced++;
      if (!browserVoiced) return;
      found++;
      const error = Math.abs(semitones(browser.pitch[other], hz));
      errors.push(error);
      if (error <= 0.5) close++;
    });
    const result = {
      lag, offlineVoiced, found, close, extra,
      coverage: offlineVoiced ? found / offlineVoiced : 0,
      agreement: found ? close / found : 0,
      medianError: median(errors) ?? 0,
      browserFrames: browser.confidence.length,
      offlineFrames: offline.hz.length,
    };
    if (!best || result.close > best.close) best = result;
  }
  return best;
}

const TONES = {
  "\u0300": "huyền", "\u0301": "sắc", "\u0309": "hỏi", "\u0303": "ngã", "\u0323": "nặng",
};
export const TONE_HINTS = {
  ngang: "reste plat, à hauteur moyenne",
  "huyền": "descend doucement, assez bas",
  "sắc": "monte vers l’aigu",
  "hỏi": "descend puis remonte, la voix devient souvent rauque",
  "ngã": "monte avec une cassure dans la voix",
  "nặng": "bas et court, s’arrête net",
};

export function tonesOf(words) {
  return words.split(/\s+/).filter(Boolean).map((syllable) => {
    const marks = syllable.normalize("NFD").match(/[\u0300\u0301\u0303\u0309\u0323]/u);
    return { syllable, tone: marks ? TONES[marks[0]] : "ngang" };
  });
}
