"""Cognitive Agent Lab — loopback-only experimental local assistant."""
from contextlib import closing, contextmanager

import base64
import json
import os
import sqlite3
import time
import threading
import io
import re
from urllib.parse import urlsplit
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal, Optional

from app import components, doubao_api, openai_api, qwen_api, stream_voice
from app.speech import router as speech_router
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from starlette.concurrency import iterate_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
DATA = Path(os.getenv('CAL_DATA_DIR', ROOT / 'data'))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'lab.sqlite3'
OLLAMA = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')

endpoint = urlsplit(OLLAMA)
if endpoint.scheme != 'http' or endpoint.hostname not in ('localhost', '127.0.0.1', '::1') or endpoint.path or endpoint.username:
    raise ValueError('OLLAMA_URL must be a local HTTP endpoint')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

local_http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
asr_lock = threading.Lock()
inference_lock = threading.Lock()
cpu_models = set()

MODEL_CATALOG = json.loads((BASE / 'static' / 'model-catalog.json').read_text('utf-8'))
CATALOG_TAGS = {entry['tag'] for entry in MODEL_CATALOG}


def local_model_tag(name):
    if name in CATALOG_TAGS:
        return True
    return bool(re.fullmatch(r'qwen[a-z0-9._-]*(?::[a-z0-9._-]+)?', name)) and 'cloud' not in name

app = FastAPI(title='Cognitive Agent Lab', version='0.5.3', docs_url='/api/docs')
app.include_router(speech_router)
app.include_router(stream_voice.router)
app.include_router(components.router)


@contextmanager
def db():
    # SQLite's own context manager ends the transaction but leaves the file open.
    with closing(sqlite3.connect(DB)) as conn, conn:
        conn.row_factory = sqlite3.Row
        yield conn


def setup():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, mode TEXT NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL, model TEXT NOT NULL DEFAULT "", source TEXT NOT NULL DEFAULT "")')
        c.execute('CREATE TABLE IF NOT EXISTS agents (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, background TEXT NOT NULL DEFAULT "", created REAL NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY, agent_id INTEGER NOT NULL, source TEXT NOT NULL, content TEXT NOT NULL, ts REAL NOT NULL)')
        if 'agent_id' not in {r['name'] for r in c.execute('PRAGMA table_info(events)')}:
            c.execute('ALTER TABLE events ADD COLUMN agent_id INTEGER')
            # Older events may belong to any persona. Keep them for export only.
            c.execute('UPDATE events SET agent_id=-1')
setup()


@contextmanager
def open_ollama(path, method='GET', payload=None, timeout=150):
    body = json.dumps(payload).encode('utf-8') if payload is not None else None
    engine = getattr(app.state, 'engine', None)
    try:
        address = engine.ready_url() if engine else OLLAMA
    except (OSError, RuntimeError) as exc:
        raise HTTPException(503, f'内置推理引擎不可用：{exc}') from exc
    req = urllib.request.Request(f'{address}{path}', data=body, method=method, headers={'Content-Type':'application/json'})
    try:
        with local_http.open(req, timeout=timeout) as response:
            yield response
    except urllib.error.HTTPError as exc:
        detail = exc.read(800).decode('utf-8','replace')
        raise HTTPException(502, f'Ollama HTTP {exc.code}: {detail}')
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(503, f'Cannot reach local Ollama at {address}: {exc}')


def request_ollama(path, method='GET', payload=None, timeout=150):
    with open_ollama(path, method, payload, timeout) as response:
        return json.load(response)


class ChatRequest(BaseModel):
    cuda: bool = True
    text: str = Field(min_length=1, max_length=12000)
    model: str = Field(min_length=1, max_length=150)
    mode: str = Field(default='conversation', max_length=32)
    agent_id: Optional[int] = None
    microphone: bool = False
    dialogue_style: Literal['standard', 'xiaozhi'] = 'standard'
    image: Optional[str] = None  # JPEG base64, not a filesystem path
    system: str = Field(default='', max_length=4000)

class QwenChatRequest(ChatRequest):
    model: qwen_api.Model
    region: qwen_api.Region = 'cn-beijing'


class DoubaoChatRequest(ChatRequest):
    model: doubao_api.Model


class AgentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    background: str = Field(default='', max_length=25000)

class MemoryRequest(BaseModel):
    source: Literal['original', 'participant', 'hypothesis']
    content: str = Field(min_length=1, max_length=1000)

class PullRequest(BaseModel):
    stream: bool = False
    model: str = Field(min_length=1, max_length=150)


@app.get('/')
def index():
    return FileResponse(BASE / 'static' / 'index.html')

def needs_engine():
    return getattr(app.state, 'engine', None) is not None and not components.location('engine')


@app.get('/api/health')
def health():
    if needs_engine():
        return {'ollama':False, 'models':0, 'backend':'ready', 'needs_engine':True}
    try:
        models = request_ollama('/api/tags', timeout=3).get('models', [])
        return {'ollama':True,'models':len(models),'backend':'ready'}
    except HTTPException:
        return {'ollama':False,'models':0,'backend':'ready'}

@app.get('/api/inference/status')
def inference_status():
    if needs_engine():
        return {'models': []}
    loaded = request_ollama('/api/ps', timeout=4).get('models', [])
    return {'models': [{'name': m.get('name'), 'vram': m.get('size_vram', 0)} for m in loaded]}


@app.get('/api/models/catalog')
def model_catalog():
    return MODEL_CATALOG


@app.get('/api/models')
def models():
    if needs_engine():
        return {'models': [], 'needs_engine': True}
    result = request_ollama('/api/tags', timeout=8)
    return {'models':[{'name':m.get('name',''),'size':m.get('size',0),'details':m.get('details',{})} for m in result.get('models',[]) if local_model_tag(m.get('name','')) and not (m.get('remote_model') or m.get('remote_host'))]}

@app.post('/api/models/pull')
def pull(req: PullRequest):
    if not local_model_tag(req.model):
        raise HTTPException(400,'请选择模型库中的模型，或输入本地 Qwen 标签。')
    payload = {'model':req.model, 'stream':req.stream}
    if req.stream:
        return ndjson_response(pull_frames(payload))
    return request_ollama('/api/pull', method='POST', payload=payload, timeout=3600)


def pull_frames(payload):
    try:
        with open_ollama('/api/pull', 'POST', payload, 3600) as response:
            for line in response:
                if not line.strip():
                    continue
                update = json.loads(line)
                yield json.dumps(update, ensure_ascii=False) + '\n'
                if update.get('error') or update.get('status') == 'success':
                    return
        detail = '下载连接提前结束，请重试。'
    except HTTPException as exc:
        detail = exc.detail
    except (OSError, ValueError, EOFError) as exc:
        detail = f'模型下载中断：{exc}'
    yield json.dumps({'error':detail}, ensure_ascii=False) + '\n'


def chat_messages(req, cloud_prefix=None):
    if req.mode not in ('conversation','vision','agent','experiment'):
        raise HTTPException(400,'Unsupported mode')
    with db() as c:
        agent = c.execute('SELECT * FROM agents WHERE id=?',(req.agent_id,)).fetchone() if req.agent_id else None
    if req.agent_id and not agent:
        raise HTTPException(404,'Agent not found')
    system = ('You are a research assistant in a Human–AI cognition installation. '
              if req.dialogue_style == 'standard' else '')
    system += ('Clearly distinguish visible/said evidence from uncertain inference. '
               'Do not claim to have feelings, subjective experience, or direct access to someone’s mental state. '
               'Reply naturally in the language the person used. ')
    if req.microphone:
        system += 'For spoken replies, start with a short, informative sentence and use natural pauses. '
    if req.dialogue_style == 'xiaozhi':
        system += ('像面对面聊天那样接话，用对方的语言说得轻松、简短。'
                   '闲聊时，对方在分享生活里的小事，就挑一个具体细节，用一两句口语回应，以陈述句收尾。'
                   '从新的内容说起，省去复述和客套。对方需要帮忙时直接解答，要步骤或代码时完整给出。'
                   '确实缺少关键信息时再问一个问题。你是通过软件聊天，只根据文字、附带画面和人物资料说话，'
                   '不编造自己的生活经历或现场见闻。 ')
    if agent:
        system += (' You are simulating a fictionalized dialogue persona based on authorized notes. '
                   'Never claim to literally be the original human. Label uncertain memories as uncertain. '
                   f'Authorized background notes:\n{agent["background"][:18000]}')
        with db() as c:
            notes = c.execute('SELECT source,content FROM memories WHERE agent_id=? ORDER BY id DESC LIMIT 12', (req.agent_id,)).fetchall()
        system += '\n记忆条目按来源记录。hypothesis 是待验证的推测；participant 是参与者的陈述；original 是原始资料。'
        for note in reversed(notes):
            system += f'\n[{note["source"]}] {note["content"][:500]}'
    if req.system:
        system += '\nAdditional research instructions: '+req.system
    messages = [{'role':'system','content':system}]
    # A short local conversation context; images are deliberately NOT saved.
    with db() as c:
        history = "SELECT kind,content FROM events WHERE mode=? AND agent_id IS ? AND kind IN ('user','assistant')"
        params = [req.mode, req.agent_id]
        if cloud_prefix:
            history += " AND model LIKE ?"
            params.append(cloud_prefix + '%')
        else:
            history += " AND model NOT LIKE 'gpt-%' AND model NOT LIKE '百炼·%' AND model NOT LIKE ?"
            params.append(doubao_api.HISTORY_PREFIX + '%')
        recent = c.execute(history + ' ORDER BY id DESC LIMIT 12', params).fetchall()
    for e in reversed(recent):
        messages.append({'role':'user' if e['kind']=='user' else 'assistant','content':e['content']})
    msg = {'role':'user','content':req.text}
    if req.image:
        raw = req.image.split(',',1)[-1]
        try:
            image_bytes=base64.b64decode(raw, validate=True)
        except Exception:
            raise HTTPException(400,'Invalid base64 image')
        if len(image_bytes)>3_000_000:
            raise HTTPException(413,'Image exceeds 3 MB')
        if image_bytes[:3]!=b'\xff\xd8\xff' and image_bytes[:8]!=b'\x89PNG\r\n\x1a\n':
            raise HTTPException(400,'Only JPEG/PNG camera frames supported')
        msg['images']=[raw]
    messages.append(msg)
    return messages


def chat_payload(req, stream=False):
    messages = chat_messages(req)
    if not local_model_tag(req.model):
        raise HTTPException(400,'请选择支持的本地模型')
    info = request_ollama('/api/show','POST',{'model':req.model})
    if info.get('remote_model') or info.get('remote_host'):
        raise HTTPException(400,'仅支持本地权重')
    if req.image and 'vision' not in info.get('capabilities',[]):
        raise HTTPException(400,'当前模型不支持图像，请在模型库中选择支持识图的模型')
    payload = {'model':req.model,'messages':messages,'stream':stream,'options':{'num_ctx':4096}}
    if not req.cuda:
        payload['options']['num_gpu'] = 0
    if 'thinking' in info.get('capabilities', []):
        payload['think'] = False
    return payload


@contextmanager
def model_session(req):
    with inference_lock:
        # Ollama can reuse a CPU runner for an automatic-placement request.
        if req.cuda and req.model in cpu_models:
            request_ollama('/api/generate', 'POST', {'model':req.model,'keep_alive':0,'stream':False})
            cpu_models.discard(req.model)
        if not req.cuda:
            cpu_models.add(req.model)
        yield


def save_reply(req, reply, t0):
    if not reply:
        raise HTTPException(502,'Model returned no text')
    source = 'microphone' if req.microphone else 'text'
    if req.image:
        source = 'camera+' + source
    with db() as c:
        c.executemany('INSERT INTO events(ts,mode,kind,content,model,source,agent_id) VALUES(?,?,?,?,?,?,?)',
                      [(time.time(), req.mode, kind, content, req.model, origin, req.agent_id)
                       for kind, content, origin in [('user',req.text,source), ('assistant',reply,'model_output')]])
    return {'reply':reply,'seconds':round(time.monotonic()-t0,2),'model':req.model,'vision':bool(req.image)}

@app.post('/api/chat')
def chat(req: ChatRequest):
    payload = chat_payload(req)
    t0 = time.monotonic()
    with model_session(req):
        result = request_ollama('/api/chat', method='POST', payload=payload, timeout=240)
    return save_reply(req, result.get('message', {}).get('content', ''), t0)


def ollama_deltas(req, payload):
    with model_session(req), open_ollama('/api/chat', 'POST', payload, 240) as response:
        for line in response:
            if not line.strip():
                continue
            chunk = json.loads(line)
            if chunk.get('error'):
                raise HTTPException(502, chunk['error'])
            delta = chunk.get('message', {}).get('content', '')
            if delta:
                yield delta
            if chunk.get('done'):
                return
        raise HTTPException(502, '模型连接提前结束，请重试。')


def reply_frames(req, deltas):
    parts = []
    t0 = time.monotonic()
    def frame(event):
        return json.dumps(event, ensure_ascii=False) + '\n'
    try:
        with closing(deltas):
            for delta in deltas:
                parts.append(delta)
                yield frame({'delta':delta})
        result = save_reply(req, ''.join(parts), t0)
        yield frame({'done':True, 'seconds':result['seconds']})
    except HTTPException as exc:
        yield frame({'error':exc.detail})
    except (OSError, ValueError, sqlite3.Error, EOFError) as exc:
        yield frame({'error':f'本地回复流中断：{exc}'})


@app.post('/api/chat/stream')
def stream_chat(req: ChatRequest):
    return ndjson_response(reply_frames(req, ollama_deltas(req, chat_payload(req, stream=True))))


@openai_api.router.post('/chat/stream')
def cloud_chat(req: ChatRequest):
    payload = openai_api.response_payload(req.model, chat_messages(req, cloud_prefix='gpt-'))
    return ndjson_response(reply_frames(req, openai_api.text_deltas(payload)))


@qwen_api.router.post('/chat/stream')
def qwen_chat(req: QwenChatRequest):
    # Namespace cloud records without changing the database shared with earlier releases.
    prefix = f'百炼·{qwen_api.SERVICES[req.region].label} / '
    payload = qwen_api.response_payload(req.model, chat_messages(req, cloud_prefix=prefix))
    record = req.model_copy(update={'model': prefix + req.model})
    return ndjson_response(reply_frames(record, qwen_api.text_deltas(payload, req.region)))


@doubao_api.router.post('/chat/stream')
def doubao_chat(req: DoubaoChatRequest):
    prefix = doubao_api.HISTORY_PREFIX
    payload = doubao_api.response_payload(req.model, chat_messages(req, cloud_prefix=prefix))
    record = req.model_copy(update={'model': prefix + req.model})
    return ndjson_response(reply_frames(record, doubao_api.text_deltas(payload)))


app.include_router(doubao_api.router)
app.include_router(openai_api.router)
app.include_router(qwen_api.router)


def ndjson_response(frames):
    async def body():
        try:
            async for frame in iterate_in_threadpool(frames):
                yield frame
        finally:
            frames.close()
    return StreamingResponse(body(), media_type='application/x-ndjson',
                             headers={'Cache-Control':'no-store'})


@app.get('/api/events')
def events(limit:int=100, mode: Optional[str]=None, persona:int=0):
    limit=min(max(limit,1),500)
    with db() as c:
        if mode is None:
            rows=c.execute('SELECT * FROM events ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
        else:
            rows=c.execute('SELECT * FROM events WHERE mode=? AND agent_id IS ? ORDER BY id DESC LIMIT ?', (mode,persona or None,limit)).fetchall()
    return {'events':[dict(x) for x in reversed(rows)]}

@app.delete('/api/events')
def clear_events():
    with db() as c:
        c.execute('DELETE FROM events')
    return {'ok':True}

@app.get('/api/events/export')
def export_events():
    from fastapi.responses import Response
    with db() as c:
        rows=[dict(x) for x in c.execute('SELECT * FROM events ORDER BY id').fetchall()]
    return Response(json.dumps(rows,ensure_ascii=False,indent=2), media_type='application/json', headers={'Content-Disposition':'attachment; filename="cognitive-lab-events.json"'})

@app.get('/api/agents')
def list_agents():
    with db() as c:
        return {'agents':[dict(x) for x in c.execute('SELECT * FROM agents ORDER BY id DESC').fetchall()]}

@app.post('/api/agents')
def create_agent(req:AgentRequest):
    with db() as c:
        cur=c.execute('INSERT INTO agents(name,background,created) VALUES(?,?,?)',(req.name,req.background,time.time()))
        return {'id':cur.lastrowid,'name':req.name}

@app.get('/api/agents/{agent_id}/memories')
def memories(agent_id: int):
    with db() as c:
        return {'memories':[dict(r) for r in c.execute('SELECT * FROM memories WHERE agent_id=? ORDER BY id DESC', (agent_id,))]}

@app.post('/api/agents/{agent_id}/memories')
def add_memory(agent_id: int, req: MemoryRequest):
    if not req.content.strip():
        raise HTTPException(400,'记忆内容不能为空')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute('SELECT id FROM agents WHERE id=?', (agent_id,)).fetchone():
            raise HTTPException(404,'Agent not found')
        cur = c.execute('INSERT INTO memories(agent_id,source,content,ts) VALUES(?,?,?,?)',
                        (agent_id, req.source, req.content.strip(), time.time()))
        return {'id':cur.lastrowid}

@app.delete('/api/agents/{agent_id}')
def delete_agent(agent_id:int):
    with db() as c:
        c.execute('DELETE FROM memories WHERE agent_id=?',(agent_id,))
        c.execute('DELETE FROM agents WHERE id=?',(agent_id,))
    return {'ok':True}

@app.post('/api/transcribe')
def transcribe(file:UploadFile=File(...)):
    if file.content_type and not (file.content_type.startswith('audio/') or file.content_type=='application/octet-stream'):
        raise HTTPException(415,'Audio files only')
    data=file.file.read(12_000_001)
    if len(data)>12_000_000:
        raise HTTPException(413,'Audio exceeds 12 MB')
    try:
        from faster_whisper import WhisperModel, vad
    except ImportError:
        raise HTTPException(501,'Local ASR is optional. Install requirements-voice.txt then restart.')
    model_dir = components.location('whisper')
    if not model_dir:
        raise HTTPException(503, '请在模型管理中下载 Whisper small。')
    with asr_lock:
        try:
            if not hasattr(app.state, 'asr'):
                # The Lite installer keeps the Silero weights with the downloaded Whisper pack.
                assets = components.vad_dir(model_dir)
                if (assets / 'silero_vad_v6.onnx').is_file():
                    vad.get_assets_path = lambda: str(assets)
                app.state.asr = WhisperModel(str(model_dir), device='cpu', compute_type='int8', local_files_only=True)
            segments, info = app.state.asr.transcribe(io.BytesIO(data), vad_filter=True, beam_size=3)
            return {'text': ' '.join(s.text.strip() for s in segments).strip(), 'language': info.language}
        except Exception as exc:
            raise HTTPException(422, f'本地语音识别失败: {exc}')

app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')
