const dialogueStyle = $('dialogueStyle');
dialogueStyle.value = localStorage.getItem('cal_dialogue_style') === 'xiaozhi' ? 'xiaozhi' : 'standard';
dialogueStyle.onchange = () => localStorage.setItem('cal_dialogue_style', dialogueStyle.value);

async function* readJsonLines(response) {
    if (!response.ok) throw Error((await response.json()).detail || '本地请求失败');
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = '';
    try {
        while (true) {
            const {value, done} = await reader.read();
            pending += value || '';
            let end;
            while ((end = pending.indexOf('\n')) >= 0) {
                const event = JSON.parse(pending.slice(0, end));
                pending = pending.slice(end + 1);
                if (event.error) throw Error(event.error);
                yield event;
            }
            if (done) {
                if (pending.trim()) {
                    const event = JSON.parse(pending);
                    if (event.error) throw Error(event.error);
                    yield event;
                }
                return;
            }
        }
    } finally {
        reader.releaseLock();
    }
}

async function readReply(endpoint, payload, onDelta) {
    const response = await fetch(endpoint, {method:'POST',
        headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    for await (const event of readJsonLines(response)) {
        if (event.delta) onDelta(event.delta);
        if (event.done) return event.seconds;
    }
    throw Error('本地回复流提前结束，请重试。');
}

async function send(text = null, includeImage = null, microphone = false) {
    if (busy) return;
    const message = (text ?? $('prompt').value).trim();
    const provider = $('provider').value;
    const cloud = provider !== 'local';
    const model = activeModel();
    if (!message) return toast('请输入问题');
    if (!model || (cloud && !keyConfigured)) {
        $('watch').checked = false;
        stopListening();
        chooseLibrary(false);
        openSettings('models');
        if (!model && provider === 'doubao') $('doubaoId').focus();
        else if (cloud) $('apiKey').focus();
        return;
    }
    let image = null;
    try {
        if (includeImage ?? $('addVision').checked) image = frame();
    } catch (e) { return toast(e.message) }

    const key = scope();
    const payload = {model, text:message, mode, image, microphone, dialogue_style:dialogueStyle.value,
        cuda:$('cudaEnabled').checked, system:$('system').value,
        agent_id:Number($('agentSelect').value) || null};
    if (provider === 'qwen') payload.region = $('qwenRegion').value;
    const endpoint = cloud ? '/api/' + provider + '/chat/stream' : '/api/chat/stream';
    const start = performance.now();
    let bubble, firstSound, elapsed;
    function updateTiming() {
        if (!bubble) return;
        const timing = [model];
        if (firstSound !== undefined) timing.push('首声 ' + firstSound + ' s');
        if (elapsed !== undefined) timing.push('生成 ' + elapsed + ' s');
        bubble.querySelector('.time').firstChild.textContent = timing.join(' · ');
    }

    busy = true;
    $('sendButton').disabled = true;
    $('runStatus').textContent = cloud ? providerName() + ' 正在生成…' : '本地生成中…';
    addBubble('user', message, image ? '附带摄像头画面' : fmtDate(Date.now()/1000));
    $('prompt').value = '';
    if (!$('voiceOut').checked) stopSpeech();
    const narration = $('voiceOut').checked ? startNarration(() => {
        firstSound = ((performance.now() - start) / 1000).toFixed(2);
        updateTiming();
    }) : null;
    try {
        elapsed = await readReply(endpoint, payload, delta => {
            if (key !== scope()) return;
            if (!bubble) {
                bubble = addBubble('assistant', '', model);
                bubble.querySelector('.replay').disabled = true;
            }
            bubble.children[1].append(delta);
            narration?.write(delta);
        });
        if (key !== scope()) return;
        narration?.write('', true);
        if (bubble?.isConnected) {
            bubble.querySelector('.replay').disabled = false;
            updateTiming();
        } else {
            await loadEvents();
        }
        $('responseTime').textContent = elapsed;
        loadActivity();
        refreshRecent();
    } catch (e) {
        narration?.stop();
        if (key !== scope()) return;
        if (bubble) bubble.remove();
        addBubble('assistant', '[ERROR] ' + e.message, 'LOCAL SERVICE');
        toast(e.message);
    } finally {
        if (key !== scope()) narration?.stop();
        busy = false;
        $('sendButton').disabled = false;
        $('runStatus').textContent = '';
    }
}
