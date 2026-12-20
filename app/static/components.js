const packDetails = {
    engine: {parent:'enginePack', icon:'cpu', title:'本地推理引擎',
        detail:'Ollama · 支持 CPU 和 NVIDIA CUDA 13。首次下载对话模型时自动获取。'},
    zipformer: {parent:'recognitionPacks', icon:'audio-lines', title:'Zipformer',
        detail:'实时识别中英文，适合连续语音对话。', mode:'stream'},
    whisper: {parent:'recognitionPacks', icon:'mic', title:'Whisper small',
        detail:'整段录音后转写，支持多种语言。', mode:'classic'},
    kokoro: {parent:'narratorPacks', icon:'volume-2', title:'Kokoro',
        detail:'8 种普通话音色，可试听并调整语速。'}
};
const activeStates = new Set(['downloading', 'installing', 'pausing']);
const componentStatus = new Map();
let pollComponents;
let refreshSequence = 0;
let preparingEngine = false;

function chooseLibrary(speech) {
    $('speechPacks').hidden = !speech;
    $('chatLibrary').hidden = speech;
    $('chatPacks').setAttribute('aria-pressed', String(!speech));
    $('voicePacks').setAttribute('aria-pressed', String(speech));
}

function showSpeechPacks() {
    chooseLibrary(true);
    if (deviceDialog.open) showSettingsPage('models');
    else openSettings('models');
}

function missingVoiceModel(key) {
    const item = componentStatus.get(key);
    return item && item.state !== 'installed';
}

function useSpeechPack(key) {
    const pack = packDetails[key];
    if (pack.mode) {
        streamVoiceMode.value = pack.mode;
        streamVoiceMode.onchange();
    } else {
        if (voicePreset() === 'system') {
            $('voicePreset').value = 'zf_xiaoxiao';
            $('voicePreset').onchange();
        }
        $('voiceOut').checked = true;
        $('voiceOut').onchange();
        showSettingsPage('devices');
        $('voicePreset').focus();
    }
    renderComponents();
}

function componentRow(item) {
    const key = item.id;
    const description = packDetails[key];
    const row = modelElement('div', 'pack-row');
    row.id = 'pack-' + key;
    row.dataset.state = item.state;
    const icon = modelElement('span', 'model-glyph');
    icon.append(modelIcon(description.icon));
    const info = modelElement('div','pack-info');
    const name = modelElement('strong', '', description.title);
    const status = modelElement('span','pack-status');
    const ready = item.state === 'installed';
    const active = activeStates.has(item.state);
    const used = ready && description.mode === streamVoiceMode.value;
    status.textContent = ready ? (used ? '使用中' : '已安装') : byteSize(item.bytes);
    status.classList.toggle('ready', ready);
    info.append(name, status, modelElement('p','pack-desc', description.detail));
    const action = modelElement('button','button');
    action.type = 'button';
    if (ready) {
        action.textContent = key === 'kokoro' ? '设置音色' : '使用';
        action.hidden = used || key === 'engine';
        action.onclick = () => useSpeechPack(key);
    } else if (active) {
        const percent = Math.floor(100 * item.completed / item.bytes);
        const progress = modelElement('progress','pack-progress');
        progress.max = item.bytes;
        progress.value = item.completed;
        progress.setAttribute('aria-label', description.title + ' 下载进度');
        const detail = item.state === 'installing' ? '正在安装…' :
            item.state === 'pausing' ? '正在暂停…' : percent + '% · ' + byteSize(item.completed) + ' / ' + byteSize(item.bytes);
        info.append(progress, modelElement('small','',detail));
        action.textContent = '暂停';
        action.disabled = item.state !== 'downloading';
        action.onclick = () => changePack(key, 'pause', action);
    } else {
        const label = item.state === 'paused' ? '继续' : item.state === 'error' ? '重试' : '下载';
        action.append(modelIcon('download'), label);
        action.onclick = () => changePack(key,'download',action);
        if (item.error) info.append(modelElement('p','pack-error',item.error));
    }
    action.setAttribute('aria-label', action.textContent + ' ' + description.title);
    row.append(icon, info, action);
    return row;
}

function renderComponents() {
    const ready = [];
    for (const item of componentStatus.values()) {
        const pack = packDetails[item.id];
        if (!pack) continue;
        const previous = $('pack-' + item.id);
        const next = componentRow(item);
        if (!previous) {
            $(pack.parent).append(next);
        } else if (previous.dataset.state !== item.state || item.state === 'installed') {
            previous.replaceWith(next);
        } else if (activeStates.has(item.state)) {
            previous.querySelector('.pack-info').replaceWith(next.querySelector('.pack-info'));
        }
        if (item.id === 'engine') $('enginePanel').hidden = item.state === 'installed';
        else if (item.state === 'installed') ready.push(pack.title);
    }
    $('audioPackSummary').textContent = ready.length ? '已安装 · ' + ready.join('、') : '下载识别模型或普通话朗读音色';
}

async function readComponents() {
    const sequence = ++refreshSequence;
    const result = await api('/api/components');
    if (sequence !== refreshSequence) return;
    let polling = false, engineReady = false, voicesReady = false;
    for (const item of result.components) {
        const previous = componentStatus.get(item.id);
        if (previous && previous.state !== 'installed' && item.state === 'installed') {
            if (item.id === 'engine') engineReady = true;
            if (item.id === 'kokoro') voicesReady = true;
            if (!deviceDialog.open) toast(packDetails[item.id].title + ' 已安装');
        }
        componentStatus.set(item.id, item);
        if (activeStates.has(item.state)) polling = true;
    }
    clearTimeout(pollComponents);
    if (polling && !preparingEngine) pollComponents = setTimeout(refreshComponents, 650);
    if (voicesReady) await loadPresets();
    renderComponents();
    if (engineReady && $('provider').value === 'local') await Promise.all([health(), loadModels()]);
}

async function refreshComponents() {
    try { await readComponents(); }
    catch (error) {
        $('audioPackSummary').textContent = error.message;
        if (Array.from(componentStatus.values()).some(item => activeStates.has(item.state))) {
            clearTimeout(pollComponents);
            pollComponents = setTimeout(refreshComponents, 2500);
        }
    }
}

async function changePack(key, action, button) {
    button.disabled = true;
    try {
        await api('/api/components/' + key + '/' + action, {method:'POST'});
        await readComponents();
    } catch (error) {
        button.disabled = false;
        if (deviceDialog.open) {
            const info = $('pack-' + key)?.querySelector('.pack-info');
            info?.append(modelElement('p','pack-error',error.message));
        } else toast(error.message);
    }
}

async function ensureEngine(tag) {
    if (!componentStatus.size) await readComponents();
    if (componentStatus.get('engine')?.state === 'installed') return true;
    const path = '/api/components/engine/download';
    let item = await api(path, {method:'POST'});
    preparingEngine = true;
    try {
        while (activeStates.has(item.state)) {
            transferStatus(tag + ' · 正在准备推理引擎 ' + Math.floor(100 * item.completed / item.bytes) + '%');
            await delay(650);
            await readComponents();
            item = componentStatus.get('engine');
        }
    } finally {
        preparingEngine = false;
        refreshComponents();
    }
    if (item.state === 'paused') {
        transferStatus('引擎下载已暂停，重新点击模型下载可继续。');
        return false;
    }
    if (item.state !== 'installed') throw Error(item.error || '请先下载推理引擎。');
    return true;
}

$('manageAudioPacks').onclick = showSpeechPacks;
$('chatPacks').onclick = () => chooseLibrary(false);
$('voicePacks').onclick = showSpeechPacks;
$('getStarted').onclick = () => { chooseLibrary(false); openSettings('models'); };
