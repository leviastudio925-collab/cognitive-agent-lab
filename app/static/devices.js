const deviceKinds = {
    audioinput: {label: '麦克风', select: $('micDevice')},
    audiooutput: {label: '扬声器', select: $('speakerDevice')},
    videoinput: {label: '摄像机', select: $('cameraDevice')}
};
const deviceId = kind => localStorage.getItem('cal_device_' + kind) || '';
const deviceDialog = $('deviceDialog');
const replyAudio = new Audio();
let playback = null;
let listRequest = 0;
const nativeAccess = () => window.pywebview?.api?.device_access;
let kokoroAvailable = false;
const voicePreset = () => kokoroAvailable ? localStorage.getItem('cal_voice_preset') || 'zf_xiaoxiao' : 'system';
$('cudaEnabled').checked = localStorage.getItem('cal_cuda') !== 'off';
$('cudaEnabled').onchange = () => {
    localStorage.setItem('cal_cuda', $('cudaEnabled').checked ? 'on' : 'off');
    deviceMessage('已保存，下一次对话或识图生效。');
    computeStatus();
};
async function computeStatus() {
    const el = $('computeState');
    if ($('provider').value !== 'local') {
        el.textContent = '当前由在线模型生成回复。切回本机后可使用 CUDA 加速。';
        return;
    }
    try {
        const {models} = await api('/api/inference/status');
        if ($('provider').value !== 'local') return;
        el.textContent = models.length ? '已加载：' + models.map(m => m.name + (m.vram ? ' · GPU ' + Math.round(m.vram/1048576) + ' MiB' : ' · CPU')).join('，') : '模型待加载。首次对话后可在此查看实际显存占用。';
    } catch (e) { el.textContent = e.message }
}
async function loadPresets() {
    const {voices} = await api('/api/voices');
    kokoroAvailable = voices.some(v => v.id !== 'system');
    const field = $('voicePreset');
    field.replaceChildren(...voices.map(v => new Option(v.name, v.id)));
    field.value = voices.some(v => v.id === voicePreset()) ? voicePreset() : 'system';
    $('voiceSpeed').disabled = field.value === 'system';
}
$('voicePreset').onchange = () => {
    stopSpeech();
    localStorage.setItem('cal_voice_preset', $('voicePreset').value);
    $('voiceSpeed').disabled = $('voicePreset').value === 'system';
};
$('voiceSpeed').value = localStorage.getItem('cal_voice_speed') || '1';
$('voiceSpeed').onchange = () => localStorage.setItem('cal_voice_speed', $('voiceSpeed').value);
$('previewPreset').onclick = () => speakReply('你好，我在这里。今天，你想聊点什么？');

function constraintsFor(id, options) {
    return id ? {...options, deviceId: {exact: id}} : options;
}

function deviceMessage(message) {
    $('deviceMessage').textContent = message;
}

async function refreshDevices() {
    const request = ++listRequest;
    const devices = await navigator.mediaDevices.enumerateDevices();
    if (request !== listRequest) return;
    const counts = [];
    for (const [kind, {label, select}] of Object.entries(deviceKinds)) {
        const saved = deviceId(kind);
        select.replaceChildren(new Option('系统默认', ''));
        const available = devices.filter(d => d.kind === kind && d.deviceId && d.deviceId !== 'default');
        counts.push(label + ' ' + available.filter(d => d.label && d.deviceId !== 'communications').length);
        available.forEach((d, i) => select.add(new Option(d.label || label + ' ' + (i + 1), d.deviceId)));
        if (saved && !available.some(d => d.deviceId === saved)) {
            const missing = new Option('已选设备当前不可用', saved);
            missing.disabled = true;
            select.add(missing);
        }
        select.value = saved;
    }
    $('deviceCounts').textContent = counts.join('　') + (devices.some(d => !d.label) ? '　部分名称未授权，请先授权。' : '');
    $('speakerDevice').disabled = !replyAudio.setSinkId && !deviceId('audiooutput');
}

async function revealDevices(kind, button) {
    button.disabled = true;
    try {
        if (nativeAccess()) {
            if (!(await nativeAccess()(kind))) return deviceMessage('设备授权未更改。');
        } else {
            const constraints = kind === 'all' ? {audio:true,video:true} : {[kind]:true};
            const media = await navigator.mediaDevices.getUserMedia(constraints);
            try { await refreshDevices() } finally { media.getTracks().forEach(track => track.stop()) }
        }
        await refreshDevices();
        deviceMessage('设备列表已更新。');
    } catch (error) {
        deviceMessage('无法读取设备。请检查连接及 Windows 和浏览器权限。' + error.message);
    } finally {
        button.disabled = false;
    }
}

function voiceStatus(message) {
    $('voiceStatus').textContent = message;
    $('interrupt').disabled = !message;
}

$('voiceOut').checked = localStorage.getItem('cal_auto_read') !== 'off';
$('voiceOut').onchange = () => {
    localStorage.setItem('cal_auto_read', $('voiceOut').checked ? 'on' : 'off');
    if (!$('voiceOut').checked) stopSpeech();
};

function stopSpeech() {
    voiceStatus('');
    window.speechSynthesis?.cancel();
    playback?.abort();
    playback = null;
    replyAudio.pause();
    replyAudio.removeAttribute('src');
    replyAudio.load();
}

function speechMessage(message) {
    if (deviceDialog.open) deviceMessage(message);
    else toast(message);
}

function playClip(blob, signal, started) {
    const url = URL.createObjectURL(blob);
    const listeners = new AbortController();
    return new Promise((resolve, reject) => {
        const ended = () => resolve();
        const failed = () => reject(Error('播放失败，请检查所选扬声器。'));
        replyAudio.addEventListener('ended', ended, {once:true, signal:listeners.signal});
        replyAudio.addEventListener('error', failed, {once:true, signal:listeners.signal});
        signal.addEventListener('abort', ended, {once:true, signal:listeners.signal});
        replyAudio.src = url;
        replyAudio.addEventListener('playing', started, {once:true, signal:listeners.signal});
        replyAudio.play().catch(reject);
    }).finally(() => { listeners.abort(); URL.revokeObjectURL(url) });
}

for (const [kind, {select}] of Object.entries(deviceKinds)) {
    select.onchange = async () => {
        const chosen = select.value;
        select.disabled = true;
        try {
            if (kind === 'audiooutput') {
                stopSpeech();
                if (replyAudio.setSinkId) await replyAudio.setSinkId(chosen);
                else if (chosen) throw Error('当前浏览器仅支持系统默认输出。');
            }
            if (kind === 'videoinput' && stream) await openCamera(chosen);
            localStorage.setItem('cal_device_' + kind, chosen);
            deviceMessage(kind === 'audioinput' && listening
                ? '麦克风已保存，将从下一段录音开始使用。' : '设备选择已保存。');
        } catch (error) {
            deviceMessage('切换失败，请检查设备连接或权限。' + error.message);
        } finally {
            select.disabled = false;
            await refreshDevices().catch(error => deviceMessage(error.message));
        }
    };
}

$('openDevices').onclick = () => {
    deviceDialog.showModal();
    showSettingsPage(activeSettingsPage);
    if (activeSettingsPage === 'devices') refreshComponents();
    $('resetAccess').hidden = !nativeAccess();
    loadPresets().catch(e => deviceMessage(e.message));
    computeStatus();
    deviceMessage('更改自动保存。授权麦克风后可查看音频设备，授权摄像机后可查看视频设备。');
    refreshDevices().catch(error => deviceMessage(error.message));
};
$('closeDevices').onclick = () => deviceDialog.close();
$('allDevices').onclick = e => revealDevices('all', e.currentTarget);
$('resetAccess').onclick = async () => {
    try {
        stopListening(); cameraOff();
        await nativeAccess()('reset');
        await refreshDevices();
        deviceMessage('工作台设备权限已重置。');
    } catch(e) { deviceMessage(e.message) }
};
$('micAccess').onclick = e => revealDevices('audio', e.currentTarget);
$('cameraAccess').onclick = e => revealDevices('video', e.currentTarget);
$('testOutput').onclick = () => speakReply('这是您选择的音频输出设备。');
$('refreshDevices').onclick = () => refreshDevices().then(() => deviceMessage('设备列表已刷新。')).catch(error => deviceMessage(error.message));
navigator.mediaDevices?.addEventListener('devicechange', () => {
    if (deviceDialog.open) refreshDevices().catch(error => deviceMessage(error.message));
});
window.addEventListener('pagehide', stopSpeech);
