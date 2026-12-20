const modelKinds = {
    chat: {label:'文字对话', icon:'messages-square'},
    vision: {label:'摄像头识图', icon:'scan-eye'},
    code: {label:'代码助手', icon:'file-text'},
    custom: {label:'本地模型', icon:'cpu'}
};
let modelCatalog = [];
let catalogRequest;
let catalogError = false;
let installedKnown = false;
let libraryScope = 'all';
let transferPercent = null;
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
        refreshComponents();
        if ($('provider').value !== 'local') loadKeyStatus();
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
    if ($('provider').value === 'local') $('modelTop').textContent = name || '选择模型';
    if (name || installedModels.length) localStorage.setItem('cal_model', name);
    renderLibrary();
}

function modelElement(type, className, text) {
    const el = document.createElement(type);
    if (className) el.className = className;
    if (text !== undefined) el.textContent = text;
    return el;
}

function modelIcon(name) {
    const icon = modelElement('i', 'ic i-' + name);
    icon.setAttribute('aria-hidden', 'true');
    return icon;
}

function modelCard(model, installed, selected) {
    const kind = modelKinds[model.category];
    const card = modelElement('article', 'model-card');
    const current = Boolean(installed && model.tag === selected);
    const pulling = model.tag === downloadingModel;
    card.classList.toggle('selected', current);
    const head = modelElement('div', 'model-card-head');
    const glyph = modelElement('span', 'model-glyph ' + model.category);
    glyph.append(modelIcon(kind.icon));
    const title = modelElement('div', 'model-card-title');
    title.append(modelElement('h4', '', model.name), modelElement('code', '', model.tag));
    head.append(glyph, title);
    if (model.recommended) head.append(modelElement('span', 'model-rec', '8 GB 推荐'));
    card.append(head, modelElement('p', 'model-desc', model.description));
    const foot = modelElement('div', 'model-card-foot');
    const metadata = modelElement('span', 'model-meta', kind.label);
    const bytes = installed?.size || model.bytes;
    if (bytes) metadata.append(modelElement('span', '', ' · ' + byteSize(bytes)));
    const action = modelElement('button', 'model-action');
    action.type = 'button';
    let label;
    if (current) {
        label = '使用中';
        action.classList.add('in-use');
        action.append(modelIcon('circle-dot'));
    } else if (installed) {
        label = '使用';
    } else {
        label = pulling ? '下载中…' : '下载';
        action.append(modelIcon('download'));
    }
    action.append(label);
    action.setAttribute('aria-label', label + ' ' + model.tag);
    action.disabled = current || (!installed && Boolean(downloadingModel));
    action.onclick = () => installed ? selectModel(model.tag) : downloadModel(model.tag);
    foot.append(metadata, action);
    card.append(foot);
    if (pulling) {
        const progress = modelElement('progress', 'card-progress');
        progress.max = 100;
        progress.setAttribute('aria-label', model.tag + ' 当前文件下载进度');
        if (transferPercent !== null) progress.value = transferPercent;
        card.append(progress);
    }
    return card;
}

function renderLibrary() {
    const byName = new Map(installedModels.map(model => [model.name, model]));
    const known = new Set(modelCatalog.map(model => model.tag));
    const entries = [...modelCatalog];
    for (const model of installedModels) {
        if (!known.has(model.name)) entries.push({tag:model.name, name:model.name, category:'custom', description:'已保存在本机的模型。'});
    }
    const query = $('modelSearch').value.trim().toLowerCase();
    const kind = $('modelCategory').value;
    const selected = $('modelSelect').value;
    const results = entries.filter(model =>
        (libraryScope === 'all' || byName.has(model.tag)) &&
        (!kind || model.category === kind) &&
        (model.name + ' ' + model.tag).toLowerCase().includes(query)
    );
    $('modelLibrary').replaceChildren(...results.map(model => modelCard(model, byName.get(model.tag), selected)));
    $('libraryInstalled').textContent = installedKnown ? byName.size : '…';
    $('libraryCount').textContent = catalogError ? '模型库读取失败，可点击刷新重试。' :
        modelCatalog.length ? results.length + ' 个模型' : '正在读取模型库…';
    const empty = !results.length && Boolean(modelCatalog.length);
    $('libraryEmpty').hidden = !empty;
    if (empty) {
        $('libraryEmpty').querySelector('p').textContent = libraryScope === 'installed' && !installedKnown ?
            '尚未取得本机安装状态，请刷新重试。' : libraryScope === 'installed' && !byName.size ?
            '尚未安装模型。打开全部模型，下载后即可使用。' : '没有符合条件的模型。';
    }
    for (const button of $('libraryScope').querySelectorAll('button')) {
        button.setAttribute('aria-pressed', String(button.dataset.scope === libraryScope));
    }
    $('pullButton').disabled = $('downloadTag').disabled = Boolean(downloadingModel);
}

async function loadCatalog() {
    if (modelCatalog.length) return;
    if (!catalogRequest) {
        catalogRequest = api('/api/models/catalog').then(entries => {
            modelCatalog = entries;
            catalogError = false;
            $('localTags').replaceChildren(...entries.map(model => new Option(model.name, model.tag)));
        }).catch(() => { catalogError = true; }).finally(() => {
            catalogRequest = null;
            renderLibrary();
        });
    }
    return catalogRequest;
}
async function loadModels() {
    const request = ++modelListRequest;
    loadCatalog();
    try {
        const {models, needs_engine} = await api('/api/models');
        if (request !== modelListRequest) return;
        installedKnown = true;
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
        $('getStarted').hidden = models.length > 0 || $('provider').value !== 'local';
        $('modelCount').textContent = models.length;
        $('modelListNote').textContent = models.length ? '切换后从下一次请求起生效。' :
            needs_engine ? '选择下方模型即可开始下载。' : '请先从下方下载一个模型。';
        selectModel(chosen);
    } catch (error) {
        if (request !== modelListRequest) return;
        $('modelListNote').textContent = '读取模型失败，可点击刷新重试。' + error.message;
        installedKnown = false;
        renderLibrary();
        toast(error.message);
    }
}

function transferStatus(message, percent = null, error = false) {
    transferPercent = percent;
    const progress = $('modelLibrary').querySelector('.card-progress');
    if (progress && percent !== null) progress.value = percent;
    else if (progress) progress.removeAttribute('value');
    $('transferBox').hidden = false;
    $('transferBox').dataset.error = String(error);
    $('transferText').textContent = message;
    $('transferBar').hidden = percent === null;
    if (percent !== null) $('transferBar').value = percent;
}

async function downloadModel(input, useAfterDownload = false) {
    if (downloadingModel) return;
    const tag = input.trim().toLowerCase();
    if (!/^[a-z0-9][a-z0-9._-]*(:[a-z0-9._-]+)?$/.test(tag) || tag.includes('cloud')) {
        const hint = '请输入有效的本地模型标签，例如 qwen3:4b。';
        transferStatus(hint, null, true);
        if (!deviceDialog.open) toast(hint);
        return;
    }
    if (!tag.startsWith('qwen') && !modelCatalog.some(model => model.tag === tag)) {
        const hint = '请选择库中的模型，或输入本地 Qwen 标签。';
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
        if (!(await ensureEngine(tag))) return;
        transferStatus(tag + ' · 正在连接模型库…');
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
        $('pullButton').textContent = '下载';
        renderLibrary();
    }
}

$('modelSearch').oninput = renderLibrary;
$('modelCategory').onchange = renderLibrary;
$('libraryScope').onclick = event => {
    const button = event.target.closest('button[data-scope]');
    if (!button) return;
    libraryScope = button.dataset.scope;
    renderLibrary();
};
$('clearModelFilters').onclick = () => {
    libraryScope = 'all';
    $('modelSearch').value = $('modelCategory').value = '';
    renderLibrary();
    $('modelSearch').focus();
};
$('devicesPageButton').onclick = () => showSettingsPage('devices');
$('modelsPageButton').onclick = () => { chooseLibrary(false); showSettingsPage('models'); };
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
function doubaoModelId() {
    const id = $('doubaoId').value.trim();
    return /^(doubao-|ep-)[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(id) && id.length <= 128 ? id : '';
}

function showDoubaoModel() {
    const selected = $('doubaoModel').value;
    const custom = selected === 'custom';
    $('doubaoId').readOnly = !custom;
    $('doubaoId').value = custom ? localStorage.getItem('cal_doubao_id') || '' : selected;
    describeDoubaoModel();
}

function describeDoubaoModel() {
    const custom = $('doubaoModel').value === 'custom';
    const invalid = custom && Boolean($('doubaoId').value) && !doubaoModelId();
    $('doubaoId').setAttribute('aria-invalid', String(invalid));
    $('doubaoHint').textContent = invalid ? '请填写以 doubao- 或 ep- 开头的 ID。' :
        custom ? '请粘贴火山方舟控制台中的模型 ID 或接入点 ID。识图需要接入点支持图片输入。' :
        '预设模型支持流式回复和摄像头识图。选择「自定义模型或接入点」可填写自己的 ID。';
}

function activeModel() {
    switch ($('provider').value) {
        case 'qwen': return $('qwenModel').value;
        case 'doubao': return doubaoModelId();
        case 'openai': return $('gptModel').value.trim();
        default: return $('modelSelect').value;
    }
}

const cloudServices = {
    qwen: {name:'通义千问', label:'阿里云百炼 API Key'},
    doubao: {name:'豆包', label:'火山方舟 API Key'},
    openai: {name:'OpenAI', label:'OpenAI API Key'}
};

function providerName() {
    return cloudServices[$('provider').value]?.name || '本机';
}

function keyUrl() {
    const provider = $('provider').value;
    const query = provider === 'qwen' ? '?region=' + encodeURIComponent($('qwenRegion').value) : '';
    return '/api/' + provider + '/key' + query;
}

let keyRequest = 0;
let keyConfigured = false;
let testRequest = 0;

function connectionState(message, state = '') {
    $('testResult').textContent = message;
    $('testResult').dataset.state = state;
}

function resetConnectionTest() {
    ++testRequest;
    $('testCloud').disabled = !keyConfigured || !activeModel() || $('saveKey').disabled || Boolean($('apiKey').value);
    connectionState($('apiKey').value ? '请先保存新密钥。' : '发送一条简短测试消息，可能产生少量费用。');
}

async function loadKeyStatus(options) {
    const request = ++keyRequest;
    const name = providerName();
    $('saveKey').disabled = $('removeKey').disabled = true;
    $('testCloud').disabled = true;
    try {
        const state = await api(keyUrl(), options);
        if (request !== keyRequest) return;
        keyConfigured = state.configured;
        const env = state.env || 'OPENAI_API_KEY';
        $('keyState').textContent = state.saved ? '已保存到 Windows 凭据管理器。' :
            state.configured ? '正在使用 ' + env + ' 环境变量。' :
            state.can_save ? '尚未配置 API Key。' : '请在启动前设置 ' + env + ' 环境变量。';
        $('removeKey').hidden = !state.saved;
        $('keyForm').hidden = !state.can_save;
        $('healthText').textContent = name + (keyConfigured ? ' · 已配置密钥' : ' · 待配置密钥');
        $('healthDot').classList.toggle('on', keyConfigured);
    } catch (e) {
        if (request === keyRequest) $('keyState').textContent = e.message;
    } finally {
        if (request === keyRequest) {
            $('saveKey').disabled = $('removeKey').disabled = false;
            resetConnectionTest();
        }
    }
}

function updateModelTitle() {
    const cloud = $('provider').value !== 'local';
    const preset = $('provider').value === 'doubao' && $('doubaoModel').value !== 'custom';
    const name = preset ? $('doubaoModel').selectedOptions[0].text.split(' · ')[0] : activeModel();
    $('modelTop').textContent = (cloud ? '联网 · ' : '') + (name || '选择模型');
    $('modelTop').title = cloud ? activeModel() : '';
}

function updateProvider() {
    const provider = $('provider').value;
    const cloud = provider !== 'local';
    const qwen = provider === 'qwen';
    ++keyRequest;
    keyConfigured = false;
    $('apiKey').value = '';
    resetConnectionTest();
    $('cloudOptions').hidden = $('mainCloud').hidden = !cloud;
    $('localOptions').hidden = $('mainLocal').hidden = cloud;
    $('qwenOptions').hidden = !qwen;
    $('doubaoOptions').hidden = provider !== 'doubao';
    $('cloudTest').hidden = !qwen && provider !== 'doubao';
    $('gptOptions').hidden = provider !== 'openai';
    $('getStarted').hidden = cloud || installedModels.length > 0;
    $('providerBadge').textContent = cloud ? providerName() + ' · 联网' : 'OLLAMA';
    $('manageCloud').textContent = '设置 ' + providerName() + ' 模型';
    $('keyLabel').textContent = cloudServices[provider]?.label || 'API Key';
    $('cudaEnabled').disabled = cloud;
    $('healthDot').classList.remove('on');
    updateModelTitle();
    if (cloud) {
        $('healthText').textContent = providerName() + ' · 检查配置…';
        $('keyState').textContent = '正在读取密钥状态…';
        $('removeKey').hidden = true;
        loadKeyStatus();
    } else {
        $('healthText').textContent = '正在连接本地引擎…';
        health().catch(e => toast(e.message));
        loadModels();
    }
}

function switchService() {
    stopListening();
    stopSpeech();
    $('watch').checked = false;
    if ($('provider').value !== 'local') $('addVision').checked = false;
    localStorage.setItem('cal_provider', $('provider').value);
    localStorage.setItem('cal_qwen_region', $('qwenRegion').value);
    updateProvider();
    computeStatus();
}

for (const [field, key] of [['provider','cal_provider'], ['qwenModel','cal_qwen_model'], ['qwenRegion','cal_qwen_region'],
        ['doubaoModel','cal_doubao_model']]) {
    const saved = localStorage.getItem(key);
    if ([...$(field).options].some(option => option.value === saved)) $(field).value = saved;
}
$('gptModel').value = localStorage.getItem('cal_gpt_model') || 'gpt-5.4-mini';
$('provider').onchange = $('qwenRegion').onchange = switchService;
showDoubaoModel();
$('doubaoModel').onchange = () => {
    localStorage.setItem('cal_doubao_model', $('doubaoModel').value);
    showDoubaoModel();
    if (!$('doubaoId').readOnly) $('doubaoId').focus();
    updateModelTitle();
    resetConnectionTest();
};
$('doubaoId').oninput = () => {
    const id = doubaoModelId();
    if (id) localStorage.setItem('cal_doubao_id', id);
    else localStorage.removeItem('cal_doubao_id');
    describeDoubaoModel();
    updateModelTitle();
    resetConnectionTest();
};
$('qwenModel').onchange = () => {
    localStorage.setItem('cal_qwen_model', activeModel());
    updateModelTitle();
    resetConnectionTest();
};
$('gptModel').onchange = () => {
    $('gptModel').value = $('gptModel').value.trim() || 'gpt-5.4-mini';
    localStorage.setItem('cal_gpt_model', $('gptModel').value);
    updateModelTitle();
};
$('apiKey').oninput = resetConnectionTest;
$('keyForm').onsubmit = event => {
    event.preventDefault();
    const key = $('apiKey').value.trim();
    $('apiKey').value = '';
    loadKeyStatus({method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({key})});
};
$('removeKey').onclick = () => loadKeyStatus({method:'DELETE'});
$('testCloud').onclick = async () => {
    const request = ++testRequest;
    $('testCloud').disabled = true;
    connectionState('正在测试…');
    try {
        const provider = $('provider').value;
        const settings = {model:activeModel()};
        if (provider === 'qwen') settings.region = $('qwenRegion').value;
        await api('/api/' + provider + '/test', {method:'POST', headers:{'Content-Type':'application/json'},
            body:JSON.stringify(settings)});
        if (request === testRequest) connectionState('连接成功，' + activeModel() + ' 可用。', 'ok');
    } catch (e) {
        if (request === testRequest) connectionState(e.message, 'error');
    } finally {
        if (request === testRequest) $('testCloud').disabled = false;
    }
};
deviceDialog.addEventListener('close', () => { $('apiKey').value = '' });
$('manageCloud').onclick = () => { chooseLibrary(false); openSettings('models'); };
updateProvider();
renderLibrary();
refreshComponents();
