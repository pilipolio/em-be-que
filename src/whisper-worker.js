const model = 'huuquyet/PhoWhisper-tiny';
let transcriber;

async function loadTranscriber() {
  const { env, pipeline } = await import('./whisper/runtime/transformers.min.js');
  env.allowLocalModels = true;
  env.allowRemoteModels = false;
  env.useBrowserCache = false;
  env.localModelPath = new URL('./whisper/models/', import.meta.url).href;
  env.backends.onnx.wasm.wasmPaths = new URL('./whisper/runtime/', import.meta.url).href;
  env.backends.onnx.wasm.numThreads = 1;
  env.backends.onnx.wasm.proxy = false;

  return pipeline('automatic-speech-recognition', model, {
    local_files_only: true,
    quantized: true,
  });
}

self.addEventListener('message', async ({ data }) => {
  try {
    const samples = data?.samples;
    if (!(samples instanceof Float32Array)) {
      throw new TypeError('Expected a Float32Array of audio samples.');
    }
    let energy = 0;
    for (const sample of samples) energy += sample * sample;
    if (!samples.length || !Number.isFinite(energy) || energy / samples.length < 0.000001) {
      self.postMessage({ text: '' });
      return;
    }

    if (!transcriber) {
      self.postMessage({ status: 'loading' });
      transcriber = loadTranscriber().catch(error => {
        transcriber = undefined;
        throw error;
      });
    }
    const transcribe = await transcriber;
    self.postMessage({ status: 'listening' });
    const result = await transcribe(samples, { language: 'vi', task: 'transcribe' });
    const text = result.text.trim();
    self.postMessage({ text: /\p{L}/u.test(text) ? text : '' });
  } catch (error) {
    self.postMessage({ error: String(error?.message ?? error) });
  }
});
