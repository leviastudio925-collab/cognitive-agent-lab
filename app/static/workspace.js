const pages = {
    conversation: ['实时对话', '开始一段对话', '输入消息，或点击下方麦克风开始录音。', 'messages-square'],
    vision: ['视觉观察', '观察摄像头画面', '在会话工具中开启摄像头，再分析当前画面。', 'scan-eye'],
    agent: ['人物记忆', '与人物对话', '在会话工具中选择人物，即可使用该人物的记忆。', 'users'],
    experiment: ['实验记录', '开始一次实验', '在会话工具中填写实验指令，然后发送第一条消息。', 'flask-conical']
};
let recentRecords = [], historyRequest = 0, recentRequest = 0;

function setFolded(folded) {
    document.body.classList.toggle('folded', folded);
    const label = folded ? '展开侧栏' : '收起侧栏';
    const toggle = $('foldSidebar');
    toggle.setAttribute('aria-expanded', String(!folded));
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
    toggle.firstElementChild.className = 'ic i-chevron-' + (folded ? 'right' : 'left');
}
const savedFold = localStorage.getItem('cal_folded');
setFolded(savedFold === null ? innerWidth < 920 : savedFold === 'yes');
$('foldSidebar').onclick = () => {
    const folded = !document.body.classList.contains('folded');
    setFolded(folded);
    localStorage.setItem('cal_folded', folded ? 'yes' : 'no');
};
document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
        e.preventDefault(); setFolded(false); $('findRecord').focus();
    }
});

function renderRecent() {
    const needle = $('findRecord').value.trim().toLocaleLowerCase();
    const matches = recentRecords.filter(e => e.content.toLocaleLowerCase().includes(needle));
    const fragment = document.createDocumentFragment();
    for (const entry of matches.slice(0, needle ? 40 : 12)) {
        const button = document.createElement('button');
        button.className = 'recent-item';
        button.title = pages[entry.mode][0] + ' · ' + entry.content;
        const icon = document.createElement('i');
        icon.className = 'ic i-file-text';
        icon.setAttribute('aria-hidden', 'true');
        const title = document.createElement('span');
        title.textContent = entry.content;
        button.append(icon, title);
        button.onclick = async () => {
            stopSpeech(); stopListening(); $('watch').checked = false;
            $('agentSelect').value = entry.agent_id || '';
            $('memoryText').value = '';
            showMemories().catch(e => toast(e.message));
            await changeMode(entry.mode);
            document.getElementById('event-' + entry.id)?.scrollIntoView({block:'center'});
        };
        fragment.append(button);
    }
    if (!fragment.childNodes.length) {
        const note = document.createElement('p');
        note.className = 'recent-note';
        note.textContent = needle ? '没有匹配的记录' : '暂无对话记录';
        fragment.append(note);
    }
    $('recentList').replaceChildren(fragment);
}
async function refreshRecent() {
    const request = ++recentRequest;
    try {
        const data = await api('/api/events?limit=100');
        if (request !== recentRequest) return;
        recentRecords = data.events.reverse().filter(e => e.kind === 'user' && e.agent_id !== -1 && Object.hasOwn(pages,e.mode));
        renderRecent();
    } catch (e) { toast(e.message) }
}
$('findRecord').oninput = renderRecent;

function showEmpty() {
    const fragment = $('emptyTranscript').content.cloneNode(true);
    const [,title, hint, icon] = pages[mode];
    fragment.querySelector('h2').textContent = title;
    fragment.querySelector('p').textContent = hint;
    fragment.querySelector('i').className = 'ic i-' + icon;
    $('transcript').append(fragment);
}
async function loadEvents() {
    const request = ++historyRequest;
    const key = scope();
    const data = await api('/api/events?limit=120&' + key);
    if (key !== scope() || request !== historyRequest) return;
    const list = data.events.filter(e => e.kind === 'user' || e.kind === 'assistant');
    $('transcript').replaceChildren();
    $('copyTranscript').disabled = !list.length;
    if (!list.length) showEmpty();
    for (const e of list) {
        const bubble = addBubble(e.kind, e.content, fmtDate(e.ts) + ' · ' + e.model);
        bubble.id = 'event-' + e.id;
    }
    loadActivity();
}
async function changeMode(next) {
    if (next !== mode) {
        stopSpeech(); stopListening(); $('watch').checked = false;
    }
    mode = next;
    $('pageName').textContent = pages[mode][0];
    $('addVision').checked = mode === 'vision';
    document.querySelectorAll('[data-mode]').forEach(el => {
        if (el.dataset.mode === mode) el.setAttribute('aria-current','page');
        else el.removeAttribute('aria-current');
    });
    try { await loadEvents() } catch (e) { toast(e.message) }
}

function openSettings(page) {
    if ($('toolsDialog').open) $('toolsDialog').close();
    activeSettingsPage = page;
    $('openDevices').click();
}
$('chooseModel').onclick = () => { chooseLibrary(false); openSettings('models'); };
$('quickAudio').onclick = () => openSettings('devices');
$('showTools').onclick = () => $('toolsDialog').showModal();
$('closeTools').onclick = () => $('toolsDialog').close();
$('sideListen').onclick = () => listening?.auto ? stopListening() : listen(true);
$('copyTranscript').onclick = async () => {
    const items = [...$('transcript').querySelectorAll('.bubble')];
    const text = items.map(el => el.children[0].textContent + '\n' + el.children[1].textContent).join('\n\n');
    try { await navigator.clipboard.writeText(text); toast('已复制当前对话') }
    catch { toast('无法访问剪贴板，请使用导出记录。') }
};

function showRecordingState(active, auto = false) {
    const label = active ? (auto ? '结束连续对话' : '结束单次录音') : '开始单次录音';
    $('recordButton').setAttribute('aria-label',label);
    $('recordButton').title = label;
    $('recordButton').firstElementChild.className = 'ic i-' + (active ? 'square' : 'mic');
    $('sideListen').setAttribute('aria-pressed', String(auto));
    $('sideListen').lastElementChild.textContent = auto ? '结束连续对话' : '连续语音对话';
    $('sideListen').title = $('sideListen').lastElementChild.textContent;
    $('sideListen').setAttribute('aria-label', $('sideListen').title);
    if (!active) {
        $('micTime').textContent = '00:00';
        resetMeter();
    }
}
function resetMeter() {
    $('levelMeter').classList.remove('active');
    for (const bar of $('levelMeter').children) bar.style.height = '';
}
function updateMeter(rms, elapsed) {
    const bars = $('levelMeter').children;
    $('levelMeter').classList.add('active');
    for (let i=0; i<bars.length-1; i++) bars[i].style.height = bars[i+1].style.height;
    bars[bars.length-1].style.height = Math.round(3 + Math.min(1,rms*7)*19) + 'px';
    const seconds = Math.floor(elapsed / 1000);
    $('micTime').textContent = [Math.floor(seconds/60), seconds%60].map(n=>String(n).padStart(2,'0')).join(':');
}
loadEvents().catch(e=>toast(e.message));
refreshRecent();
