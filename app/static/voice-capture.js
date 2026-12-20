class VoiceCapture extends AudioWorkletProcessor {
    constructor() {
        super();
        this.frame = new Int16Array(Math.round(sampleRate * 0.08));
        this.used = 0;
        this.power = 0;
        this.finished = false;
        this.port.onmessage = () => {
            this.flush();
            this.finished = true;
            this.port.postMessage({finished:true});
        };
    }
    flush() {
        if (!this.used) return;
        const pcm = this.frame.slice(0, this.used);
        this.port.postMessage({pcm:pcm.buffer, rms:Math.sqrt(this.power / this.used)}, [pcm.buffer]);
        this.used = 0;
        this.power = 0;
    }
    process(inputs) {
        if (this.finished) return false;
        const mono = inputs[0][0];
        if (mono) {
            for (const value of mono) {
                this.frame[this.used++] = Math.max(-32768, Math.min(32767, Math.round(value * 32768)));
                this.power += value * value;
                if (this.used === this.frame.length) this.flush();
            }
        }
        return true;
    }
}
registerProcessor('voice-capture', VoiceCapture);
