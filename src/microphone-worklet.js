class PracticeMicrophone extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(2048);
    this.used = 0;
    this.finished = false;
    this.port.onmessage = () => {
      this.finished = true;
      this.port.postMessage(this.buffer.slice(0, this.used));
      this.port.postMessage(null);
    };
  }

  process(inputs) {
    if (this.finished) return false;
    const channel = inputs[0][0];
    if (channel) {
      for (const sample of channel) {
        this.buffer[this.used++] = sample;
        if (this.used === this.buffer.length) {
          this.port.postMessage(this.buffer, [this.buffer.buffer]);
          this.buffer = new Float32Array(2048);
          this.used = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("practice-microphone", PracticeMicrophone);
