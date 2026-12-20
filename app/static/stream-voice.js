const streamVoiceMode = $('streamVoiceMode');
streamVoiceMode.value = localStorage.getItem('cal_voice_mode') === 'classic' ? 'classic' : 'stream';
streamVoiceMode.onchange = () => {
    stopListening();
    stopSpeech();
    localStorage.setItem('cal_voice_mode', streamVoiceMode.value);
};

async function voiceChannel(path, signal) {
    signal.throwIfAborted();
    const url = new URL(path, location.href);
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(url);
    socket.binaryType = 'arraybuffer';
    const close = () => socket.close();
    signal.addEventListener('abort', close, {once:true});
    const frames = new ReadableStream({start(inbox) {
        socket.onmessage = event => inbox.enqueue(event.data);
        socket.onclose = () => {
            signal.removeEventListener('abort', close);
            inbox.close();
        };
    }}).getReader();
    await new Promise((resolve, reject) => {
        socket.onopen = resolve;
        socket.onerror = () => reject(Error('无法连接本机流式语音服务。'));
        socket.addEventListener('close', () => reject(Error('流式语音连接已关闭。')), {once:true});
    });
    return {
        close,
        send(value) {
            if (socket.readyState !== WebSocket.OPEN || socket.bufferedAmount > 512000) throw Error('流式连接未能及时传输音频。');
            socket.send(value instanceof ArrayBuffer ? value : JSON.stringify(value));
        },
        async read() {
            const {done, value} = await frames.read();
            if (done) throw Error('流式语音连接提前结束。');
            if (value instanceof ArrayBuffer) return value;
            const event = JSON.parse(value);
            if (event.error) throw Error(event.error);
            return event;
        }
    };
}

async function captureStreaming(session) {
    const signal = session.controller.signal;
    const channel = await voiceChannel('/api/voice/listen', signal);
    let node, failed;
    const partial = $('liveWords');
    try {
        channel.send({rate:session.context.sampleRate, auto:session.auto});
        if (!(await channel.read()).ready) throw Error('流式识别未就绪。');
        signal.throwIfAborted();
        node = new AudioWorkletNode(session.context, 'voice-capture', {
            channelCount:1, channelCountMode:'explicit', numberOfOutputs:1, outputChannelCount:[1]
        });
        let elapsed = 0;
        node.port.onmessage = ({data}) => {
            if (signal.aborted || failed) return;
            try {
                if (data.finished) channel.send({finish:true});
                else {
                    channel.send(data.pcm);
                    elapsed += data.pcm.byteLength / (2 * session.context.sampleRate) * 1000;
                    updateMeter(data.rms, elapsed);
                }
            } catch (error) { failed = error; channel.close(); }
        };
        session.finish = () => {
            session.finish = () => {};
            node.port.postMessage('finish');
        };
        session.source.connect(node);
        node.connect(session.context.destination); // Worklet output stays silent.
        $('speechState').textContent = session.auto ? '正在听，停顿后回答' : '实时转写中';
        while (true) {
            const event = await channel.read();
            signal.throwIfAborted();
            if (typeof event.final === 'string') return event.final;
            if (typeof event.partial === 'string') {
                partial.textContent = event.partial;
                partial.hidden = !event.partial;
            }
        }
    } catch (error) {
        throw failed || error;
    } finally {
        session.finish = null;
        if (node) {
            node.port.onmessage = null;
            node.port.close();
            session.source.disconnect(node);
            node.disconnect();
        }
        channel.close();
        if (session === listening) {
            resetMeter();
            partial.hidden = true;
            partial.textContent = '';
        }
    }
}

async function playStreamingVoice(reader, voice, speed, output, signal, started) {
    // Open the device only when the LLM has a speakable phrase.
    const firstPhrase = await reader.read();
    if (firstPhrase.done || signal.aborted) return;
    let context, channel, bus, deadline = 0, first = true, lastEnded = Promise.resolve();
    let senderError, inFlight = 0, resumeSender;
    const cancelled = new Promise(resolve => signal.addEventListener('abort', resolve, {once:true}));
    const mute = () => { if (bus) bus.gain.value = 0; };
    signal.addEventListener('abort', mute, {once:true});

    async function sendText() {
        let phrase = firstPhrase;
        while (!phrase.done && !signal.aborted) {
            if (inFlight >= 2) await new Promise(resolve => { resumeSender = resolve; });
            if (signal.aborted || !channel) return;
            inFlight++;
            channel.send({text:phrase.value});
            phrase = await reader.read();
        }
        if (!signal.aborted && channel) channel.send({finish:true});
    }

    try {
        context = new AudioContext();
        bus = context.createGain();
        bus.connect(context.destination);
        if (output) await context.setSinkId(output);
        await Promise.race([context.resume(), cancelled]);
        signal.throwIfAborted();
        channel = await voiceChannel('/api/voice/speak', signal);
        channel.send({voice, speed});
        if (!(await channel.read()).ready) throw Error('流式朗读未就绪。');
        voiceStatus('正在合成首句…');
        // Text can travel upstream while audio from the previous phrase is arriving.
        const sending = sendText().catch(error => { senderError = error; channel?.close(); });
        while (!signal.aborted) {
            const header = await channel.read();
            if (header.done) break;
            const packet = await channel.read();
            signal.throwIfAborted();
            if (!(packet instanceof ArrayBuffer) || !packet.byteLength || !header.rate) throw Error('收到无效语音数据。');
            const pcm = new Int16Array(packet);
            const clip = context.createBuffer(1, pcm.length, header.rate);
            const samples = clip.getChannelData(0);
            for (let i = 0; i < pcm.length; i++) samples[i] = pcm[i] / 32768;
            const source = context.createBufferSource();
            source.buffer = clip;
            source.connect(bus);
            lastEnded = new Promise(resolve => { source.onended = () => { source.disconnect(); resolve(); }; });
            const at = Math.max(context.currentTime + 0.012, deadline);
            source.start(at);
            deadline = at + clip.duration;
            if (first) { first = false; started(); }
            while (!signal.aborted && deadline - context.currentTime > 2.5) await delay(60);
            inFlight--;
            resumeSender?.();
            resumeSender = null;
        }
        if (!signal.aborted) {
            await sending;
            await Promise.race([lastEnded, cancelled]);
        }
    } catch (error) {
        throw senderError || error;
    } finally {
        signal.removeEventListener('abort', mute);
        channel?.close();
        channel = null;
        resumeSender?.();
        if (context && context.state !== 'closed') await context.close();
    }
}
