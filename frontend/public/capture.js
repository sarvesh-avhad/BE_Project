class LectureCapture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.buffer = new Int16Array(8000)
    this.used = 0
    this.active = true
    this.port.onmessage = ({data}) => {
      if (data === 'flush') {
        this.active = false
        if (this.used) this.port.postMessage(this.buffer.slice(0, this.used).buffer)
        this.port.postMessage('flushed')
      }
    }
  }
  process(inputs) {
    if (!this.active) return false
    const input = inputs[0]?.[0]
    if (!input) return true
    for (const value of input) {
      const sample = Math.max(-1, Math.min(1, value))
      this.buffer[this.used++] = Math.round(sample * (sample < 0 ? 32768 : 32767))
      if (this.used === this.buffer.length) {
        this.port.postMessage(this.buffer.buffer, [this.buffer.buffer])
        this.buffer = new Int16Array(8000)
        this.used = 0
      }
    }
    return true
  }
}
registerProcessor('lecture-capture', LectureCapture)
