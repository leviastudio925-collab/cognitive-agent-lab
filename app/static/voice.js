let listening = null;
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

function stopListening() {
    const session = listening;
    listening = null;
    $('continuous').checked = false;
    if (session) {
        if (session.auto) stopSpeech();
        session.controller.abort();
        if (session.recorder?.state === 'recording') session.recorder.stop();
        session.stream?.getTracks().forEach(track => track.stop());
        session.context?.close().catch(() => {});
    }
    $('recordButton').textContent = '◉ Mic';
    $('speechState').textContent = '麦克风已关闭';
}

async function captureUtterance(session) {
    const chunks = [];
    const recorder = new MediaRecorder(session.stream);
    session.recorder = recorder;
    const ended = new Promise((resolve, reject) => {
        recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data) };
        recorder.onerror = () => reject(Error('麦克风录制失败'));
        recorder.onstop = () => resolve(new Blob(chunks, {type: recorder.mimeType}));
    });
    let heard = false;
    let lastVoice = 0;
    const started = performance.now();
    const samples = new Float32Array(session.analyser.fftSize);
    recorder.start();
    const timer = setInterval(() => {
        if (recorder.state !== 'recording') return;
        session.analyser.getFloatTimeDomainData(samples);
        const rms = Math.sqrt(samples.reduce((sum, v) => sum + v*v, 0) / samples.length);
        const now = performance.now();
        if (rms > 0.018) { heard = true; lastVoice = now }
        if (now - started > 20000 || (session.auto && heard && now - lastVoice > 800)) recorder.stop();
    }, 80);
    try {
        const blob = await ended;
        return heard || !session.auto ? blob : null;
    } finally {
        clearInterval(timer);
    }
}

async function listen(auto) {
    stopListening();
    const session = {auto, controller: new AbortController()};
    listening = session;
    $('continuous').checked = auto;
    try {
        if (!window.MediaRecorder) throw Error('当前浏览器不支持录音');
        if (auto && !activeModel()) throw Error('请先选择对话模型');
        session.context = new AudioContext();
        await session.context.resume();
        session.analyser = session.context.createAnalyser();
        do {
            while (listening === session && (busy || playback || window.speechSynthesis?.speaking || window.speechSynthesis?.pending)) await delay(100);
            if (listening !== session) break;
            const selected = deviceId('audioinput');
            if (!session.stream || selected !== session.deviceId) {
                const audio = constraintsFor(selected, {echoCancellation:true});
                const next = await navigator.mediaDevices.getUserMedia({audio});
                if (session !== listening) { next.getTracks().forEach(t=>t.stop()); break }
                session.source?.disconnect();
                session.stream?.getTracks().forEach(t=>t.stop());
                session.stream = next;
                session.deviceId = selected;
                session.source = session.context.createMediaStreamSource(next);
                session.source.connect(session.analyser);
                next.getAudioTracks()[0].onended = () => {
                    if (listening === session && session.stream === next) {
                        stopListening();
                        toast('麦克风已断开，请在设备设置中重新选择。');
                    }
                };
            }
            $('speechState').textContent = auto ? '正在听，停顿后自动回答' : '正在录音';
            $('recordButton').textContent = auto ? '结束对话' : '结束录音';
            const blob = await captureUtterance(session);
            if (listening !== session) break;
            if (!blob) continue;
            $('speechState').textContent = '本地转写中…';
            const form = new FormData();
            form.append('file', blob, 'microphone.webm');
            const result = await api('/api/transcribe', {method:'POST', body:form, signal:session.controller.signal});
            if (listening !== session) break;
            if (result.text && auto) {
                $('speechState').textContent = '模型回答中…';
                await send(result.text, null, true);
            } else if (result.text) {
                $('prompt').value = ($('prompt').value + ' ' + result.text).trim();
            }
        } while (auto && listening === session);
    } catch (e) {
        if (session === listening) toast(e.message);
    } finally {
        if (session === listening) stopListening();
    }
}

$('continuous').onchange = () => $('continuous').checked ? listen(true) : stopListening();
$('recordButton').onclick = () => {
    if (!listening) return listen(false);
    if (!listening.auto && listening.recorder?.state === 'recording') listening.recorder.stop();
    else stopListening();
};
$('interrupt').onclick = stopSpeech;
window.speechSynthesis?.getVoices();
window.addEventListener('pagehide', stopListening);
