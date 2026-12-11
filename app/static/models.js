const modelCatalog = [
    {tag:'qwen3:1.7b', purpose:'轻量文字对话', size:'约 1.4 GB'},
    {tag:'qwen3:4b', purpose:'通用文字对话', size:'约 2.5 GB'},
    {tag:'qwen3-vl:2b', purpose:'轻量识图与对话', size:'约 1.9 GB'},
    {tag:'qwen3-vl:4b', purpose:'图像理解与对话', size:'约 3.3 GB'}
];
let installedModels = [];
let modelListRequest = 0;
let downloadingModel = '';
let activeSettingsPage = 'devices';

function showSettingsPage(page) {
    activeSettingsPage = page;
    const models = page === 'models';
    $('modelsPage').hidden = !models;
    $('devicesPage').hidden = models;
    $('modelsPageButton').setAttribute('aria-pressed', String(models));
    $('devicesPageButton').setAttribute('aria-pressed', String(!models));
    deviceDialog.scrollTop = 0;
    if (models) {
        if ($('provider').value === 'openai') loadKeyStatus();
        else loadModels();
    }
}

function byteSize(bytes) {
    if (bytes >= 1e9) return (bytes / 1e9).toFixed(1) + ' GB';
    if (bytes >= 1e6) return (bytes / 1e6).toFixed(1) + ' MB';
    if (bytes >= 1000) return Math.round(bytes / 1000) + ' kB';
    return bytes + ' B';
}

function selectModel(name) {
    $('modelSelect').value = name;
    $('settingsModel').value = name;
    if ($('provider').value === 'local') $('modelTop').textContent = name || 'No model selected';
    localStorage.setItem('cal_model', name);
    renderLibrary();
}

function renderLibrary() {
    const rows = document.createDocumentFragment();
    for (const {tag, purpose, size} of modelCatalog) {
        const installed = installedModels.find(m => m.name === tag);
        const row = document.createElement('div');
        row.className = 'model-row';
        const info = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = tag;
        const details = document.createElement('small');
        details.textContent = purpose + ' · ' + (installed ? byteSize(installed.size) + ' · 已安装' : size);
        info.append(name, details);
        row.append(info);
        if (installed && tag === $('modelSelect').value) {
            const current = document.createElement('span');
            current.textContent = '使用中';
            current.className = 'in-use';
            row.append(current);
        } else {
            const action = document.createElement('button');
            action.className = 'button';
            action.textContent = installed ? '使用' : downloadingModel === tag ? '下载中…' : '下载';
            action.setAttribute('aria-label', action.textContent + ' ' + tag);
            action.disabled = !installed && Boolean(downloadingModel);
            action.onclick = () => installed ? selectModel(tag) : downloadModel(tag);
            row.append(action);
        }
        rows.append(row);
    }
    $('modelLibrary').replaceChildren(rows);
    $('pullButton').disabled = $('downloadTag').disabled = Boolean(downloadingModel);
}

async function loadModels() {
    const request = ++modelListRequest;
    try {
        const {models} = await api('/api/models');
        if (request !== modelListRequest) return;
        installedModels = models;
        const saved = $('modelSelect').value || localStorage.getItem('cal_model');
        const fallback = models.find(m => m.name === 'qwen3-vl:2b') || models[0];
        const chosen = models.some(m => m.name === saved) ? saved : fallback?.name || '';
        for (const select of [$('modelSelect'), $('settingsModel')]) {
            select.replaceChildren(new Option(models.length ? '选择本地模型' : '暂无已安装模型', ''));
            for (const model of models) {
                select.add(new Option(model.name + ' · ' + byteSize(model.size), model.name));
            }
        }
        $('modelCount').textContent = models.length;
        $('modelListNote').textContent = models.length ? '切换后从下一次请求起生效。' : '请先从下方下载一个模型。';
        selectModel(chosen);
    } catch (error) {
        if (request !== modelListRequest) return;
        $('modelListNote').textContent = '读取模型失败，可点击刷新重试。' + error.message;
        toast(error.message);
    }
}

function transferStatus(message, percent = null, error = false) {
    $('transferBox').hidden = false;
    $('transferBox').dataset.error = String(error);
    $('transferText').textContent = message;
    $('transferBar').hidden = percent === null;
    if (percent !== null) $('transferBar').value = percent;
}

async function downloadModel(input, useAfterDownload = false) {
    if (downloadingModel) return;
    const tag = input.trim().toLowerCase();
    if (!/^qwen[a-z0-9._-]*(:[a-z0-9._-]+)?$/.test(tag) || tag.includes('cloud')) {
        const hint = '请输入本地 Qwen 标签，例如 qwen3:4b。';
        transferStatus(hint, null, true);
        if (!deviceDialog.open) toast(hint);
        return;
    }
    const originalModel = $('modelSelect').value;
    downloadingModel = tag;
    renderLibrary();
    transferStatus(tag + ' · 正在连接模型库…');
    $('pullButton').textContent = '下载中…';
    try {
        const response = await fetch('/api/models/pull', {method:'POST',
            headers:{'Content-Type':'application/json'}, body:JSON.stringify({model:tag, stream:true})});
        let complete = false;
        for await (const event of readJsonLines(response)) {
            if (event.status === 'success') {
                complete = true;
                break;
            }
            if (event.total > 0) {
                const bytes = Math.min(event.total, Math.max(0, event.completed || 0));
                const percent = Math.floor(100 * bytes / event.total);
                transferStatus(tag + ' · 当前文件 ' + percent + '% · ' + byteSize(bytes) + ' / ' + byteSize(event.total), percent);
                $('pullButton').textContent = percent + '%';
            } else {
                const stages = {'pulling manifest':'正在获取模型清单', 'verifying sha256 digest':'正在校验文件', 'writing manifest':'正在保存模型'};
                transferStatus(tag + ' · ' + (stages[event.status] || event.status || '正在下载'));
            }
        }
        if (!complete) throw Error('下载连接中断，请重试。');
        await loadModels();
        const name = tag.includes(':') ? tag : tag + ':latest';
        if (useAfterDownload && originalModel === $('modelSelect').value && installedModels.some(m => m.name === name)) {
            selectModel(name);
        }
        transferStatus(tag + ' · 已下载');
        if (!deviceDialog.open) toast('模型已下载：' + tag);
    } catch (error) {
        const message = tag + ' · 下载失败，可点击下载重试。' + error.message;
        transferStatus(message, null, true);
        if (!deviceDialog.open) toast(message);
    } finally {
        downloadingModel = '';
        $('pullButton').textContent = 'Pull';
        renderLibrary();
    }
}

$('devicesPageButton').onclick = () => showSettingsPage('devices');
$('modelsPageButton').onclick = () => showSettingsPage('models');
$('settingsRefresh').onclick = loadModels;
$('refreshModels').onclick = () => Promise.all([health(), loadModels()]).catch(e => toast(e.message));
for (const select of [$('modelSelect'), $('settingsModel')]) {
    select.onchange = () => selectModel(select.value);
}
$('customModelForm').onsubmit = event => {
    event.preventDefault();
    downloadModel($('settingsTag').value);
};
$('pullButton').onclick = () => downloadModel($('pullName').value, true);
function activeModel() {
    return $('provider').value === 'openai' ? $('gptModel').value.trim() : $('modelSelect').value;
}

function showKeyState(state) {
    $('keyState').textContent = state.saved ? '已保存到 Windows 凭据管理器。' :
        state.configured ? '正在使用 OPENAI_API_KEY 环境变量。' : '尚未配置 API Key。';
    $('removeKey').hidden = !state.saved;
    $('keyForm').hidden = !state.can_save;
}
async function loadKeyStatus() {
    try { showKeyState(await api('/api/openai/key')) }
    catch (e) { $('keyState').textContent = e.message }
}

function updateProvider() {
    const cloud = $('provider').value === 'openai';
    $('cloudOptions').hidden = $('mainCloud').hidden = !cloud;
    $('localOptions').hidden = $('mainLocal').hidden = cloud;
    $('providerBadge').textContent = cloud ? 'OPENAI · 联网' : 'OLLAMA';
    $('modelTop').textContent = activeModel() || 'No model selected';
    $('cudaEnabled').disabled = cloud;
    if (cloud && deviceDialog.open) loadKeyStatus();
}
$('provider').value = localStorage.getItem('cal_provider') === 'openai' ? 'openai' : 'local';
$('gptModel').value = localStorage.getItem('cal_gpt_model') || 'gpt-5.4-mini';
$('provider').onchange = () => {
    stopListening();
    stopSpeech();
    $('watch').checked = false;
    $('apiKey').value = '';
    localStorage.setItem('cal_provider', $('provider').value);
    updateProvider();
    if ($('provider').value === 'local') loadModels();
};
$('gptModel').onchange = () => {
    $('gptModel').value = $('gptModel').value.trim() || 'gpt-5.4-mini';
    localStorage.setItem('cal_gpt_model', $('gptModel').value);
    updateProvider();
};
$('keyForm').onsubmit = async event => {
    event.preventDefault();
    const key = $('apiKey').value.trim();
    $('apiKey').value = '';
    try {
        showKeyState(await api('/api/openai/key', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({key})}));
    } catch (e) { $('keyState').textContent = e.message }
};
$('removeKey').onclick = async () => {
    try { showKeyState(await api('/api/openai/key', {method:'DELETE'})) }
    catch (e) { $('keyState').textContent = e.message }
};
deviceDialog.addEventListener('close', () => { $('apiKey').value = '' });
$('manageCloud').onclick = () => {
    $('openDevices').click();
    showSettingsPage('models');
};
updateProvider();
renderLibrary();
loadModels();
