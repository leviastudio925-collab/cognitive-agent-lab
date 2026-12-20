// Prefer a short first phrase, then use longer phrases to preserve prosody.
function phraseEnd(text, first, final, conversational = false) {
    const chinese = /[\u3400-\u9fff]/u.test(text);
    let limit = chinese ? (first ? 24 : 56) : (first ? 80 : 160);
    if (conversational) limit = chinese ? (first ? 42 : 84) : (first ? 110 : 200);
    const minClause = conversational ? (first ? 10 : 22) : (first ? 2 : 16);
    const sample = text.slice(0, limit);
    const punctuation = /[。！？!?；;：:\n.,，、]/gu;
    for (const match of sample.matchAll(punctuation)) {
        const i = match.index, mark = match[0];
        if (/[.,，:]/u.test(mark) && /\d/u.test(text[i - 1] || '') &&
            (/\d/u.test(text[i + 1] || '') || (!final && i + 1 === text.length))) continue;
        if (conversational && mark === '、') continue;
        if (/[,，、:：]/u.test(mark) && i < minClause) continue;
        if (!/[\p{L}\p{N}]/u.test(sample.slice(0, i))) continue;
        return i + 1 + (text.slice(i + 1).match(/^[”’」』）"'。！？!?]*/u)[0].length);
    }
    if (text.length < limit) return final ? text.length : 0;
    const space = sample.lastIndexOf(' ');
    if (!chinese && space >= limit / 2) return space + 1;
    return /[\uD800-\uDBFF]/u.test(sample.slice(-1)) ? limit - 1 : limit;
}

function localUtterance(text, signal, started) {
    const synth = window.speechSynthesis;
    const lang = /[\u3400-\u9fff]/u.test(text) ? 'zh' : 'en';
    const voice = synth?.getVoices().find(v => v.localService && v.lang.toLowerCase().startsWith(lang));
    if (!voice) throw Error('请安装对应语言的系统语音。');
    return new Promise((resolve, reject) => {
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.voice = voice;
        utterance.lang = voice.lang;
        utterance.onstart = started;
        const ended = () => {
            signal.removeEventListener('abort', ended);
            resolve();
        };
        utterance.onend = ended;
        utterance.onerror = e => {
            signal.removeEventListener('abort', ended);
            reject(Error(e.error));
        };
        signal.addEventListener('abort', ended, {once:true});
        synth.speak(utterance);
    });
}

function startNarration(onFirstSound = () => {}) {
    stopSpeech();
    const controller = new AbortController();
    const {signal} = controller;
    playback = controller;
    const output = deviceId('audiooutput');
    const voice = voicePreset();
    const conversational = $('dialogueStyle').value === 'xiaozhi';
    const speed = Number($('voiceSpeed').value);
    const systemBrowser = voice === 'system' && !output && !window.chrome?.webview;
    let queue;
    const reader = new ReadableStream({start(channel) { queue = channel }}).getReader();
    let pending = '', first = true, played = false, finished = false;
    signal.addEventListener('abort', () => reader.cancel(), {once:true});
    voiceStatus('正在等待首句…');

    function write(text, final = false) {
        if (signal.aborted || finished) return;
        pending += text;
        let cut;
        while ((cut = phraseEnd(pending, first, final, conversational)) > 0) {
            const phrase = pending.slice(0, cut).trim();
            pending = pending.slice(cut);
            if (!/[\p{L}\p{N}]/u.test(phrase)) continue;
            queue.enqueue(phrase);
            first = false;
        }
        if (final) {
            finished = true;
            queue.close();
        }
    }

    async function fetchClip() {
        const {done, value} = await reader.read();
        if (done || signal.aborted) return null;
        if (!played) voiceStatus('正在合成首句…');
        if (systemBrowser) return value;
        const response = await fetch('/api/speech', {method:'POST', signal,
            headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:value, voice, speed})});
        if (!response.ok) throw Error((await response.json()).detail);
        return response.blob();
    }

    function started() {
        if (signal.aborted) return;
        voiceStatus('正在朗读…');
        if (!played) {
            played = true;
            onFirstSound();
        }
    }

    async function play() {
        try {
            if (streamVoiceMode.value === 'stream' && voice !== 'system' &&
                (!output || 'setSinkId' in AudioContext.prototype)) {
                await playStreamingVoice(reader, voice, speed, output, signal, started);
                return;
            }
            if (output || replyAudio.sinkId) await replyAudio.setSinkId(output);
            let clip = await fetchClip();
            while (clip && !signal.aborted) {
                // Render at most one clip ahead while this clip plays.
                const ahead = fetchClip().then(value => ({value}), error => ({error}));
                if (systemBrowser) await localUtterance(clip, signal, started);
                else await playClip(clip, signal, started);
                const next = await ahead;
                if (next.error) throw next.error;
                clip = next.value;
            }
        } catch (error) {
            if (!signal.aborted) speechMessage('朗读失败：' + error.message);
        } finally {
            controller.abort();
            if (playback === controller) {
                playback = null;
                voiceStatus('');
            }
        }
    }
    const done = play();
    return {write, done, stop() { if (playback === controller) stopSpeech() }};
}

function speakReply(text) {
    const narration = startNarration();
    narration.write(text, true);
    return narration.done;
}

loadPresets().then(() => {
    if ($('voiceOut').checked && voicePreset() !== 'system') {
        fetch('/api/speech/prepare', {method:'POST'}).catch(() => {});
    }
}).catch(error => toast(error.message));
