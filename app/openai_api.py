"""Optional cloud inference through the OpenAI Responses API."""
import json
import os
import re
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, SecretStr

CREDENTIAL = 'CognitiveAgentLab/OpenAI'
ENDPOINT = 'https://api.openai.com/v1/responses'


def desktop_request(request: Request):
    host = request.headers.get('host', '')
    origin = request.headers.get('origin')
    if (host not in ('127.0.0.1:8765', 'localhost:8765') or
            (origin is not None and origin != 'http://' + host) or
            request.headers.get('sec-fetch-site') == 'cross-site'):
        raise HTTPException(403, '请从本地工作台访问 OpenAI 设置和对话。')


router = APIRouter(prefix='/api/openai', dependencies=[Depends(desktop_request)])


def windows_key():
    if os.name != 'nt':
        return ''
    import pywintypes
    import win32cred
    try:
        blob = win32cred.CredRead(CREDENTIAL, win32cred.CRED_TYPE_GENERIC)['CredentialBlob']
    except pywintypes.error as exc:
        if exc.winerror == 1168:
            return ''
        raise HTTPException(503, 'Windows 凭据管理器暂时不可用。') from exc
    return blob.decode('utf-16-le')


def key_status():
    saved = bool(windows_key())
    return {'saved':saved, 'configured':saved or bool(os.getenv('OPENAI_API_KEY')),
            'can_save':os.name == 'nt'}


@router.get('/key')
def status():
    return key_status()


class CredentialInput(BaseModel):
    key: SecretStr


@router.put('/key')
def set_key(body: CredentialInput):
    if os.name != 'nt':
        raise HTTPException(400, '请在启动前设置 OPENAI_API_KEY 环境变量。')
    import win32cred
    value = body.key.get_secret_value().strip()
    if not re.fullmatch(r'[\x21-\x7e]{12,1024}', value):
        raise HTTPException(400, '密钥格式无效。')
    try:
        win32cred.CredWrite({'Type':win32cred.CRED_TYPE_GENERIC, 'TargetName':CREDENTIAL,
                             'CredentialBlob':value, 'UserName':'OpenAI',
                             'Persist':win32cred.CRED_PERSIST_LOCAL_MACHINE}, 0)
    except OSError as exc:
        raise HTTPException(503, '保存 Windows 凭据失败。') from exc
    return key_status()


@router.delete('/key')
def remove_key():
    if windows_key():
        import win32cred
        win32cred.CredDelete(CREDENTIAL, win32cred.CRED_TYPE_GENERIC)
    return key_status()


def response_payload(model, messages):
    if not re.fullmatch(r'gpt-[a-zA-Z0-9._-]+', model):
        raise HTTPException(400, '请输入支持 Responses API 的 GPT 模型 ID。')
    inputs = []
    for msg in messages[1:]:
        if 'images' in msg:
            raw = msg['images'][0]
            mime = 'image/jpeg' if raw.startswith('/9j/') else 'image/png'
            content = [{'type':'input_text', 'text':msg['content']},
                       {'type':'input_image', 'image_url':f'data:{mime};base64,{raw}'}]
        else:
            content = msg['content']
        inputs.append({'role':msg['role'], 'content':content})
    return {'model':model, 'instructions':messages[0]['content'], 'input':inputs,
            'store':False, 'stream':True}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


transport = urllib.request.build_opener(NoRedirect())


def events(response):
    lines = []
    for line in response:
        line = line.rstrip(b'\r\n')
        if line.startswith(b'data:'):
            lines.append(line[5:].lstrip())
        elif not line and lines:
            yield json.loads(b'\n'.join(lines))
            lines.clear()
    if lines:
        yield json.loads(b'\n'.join(lines))


def text_deltas(payload):
    key = windows_key() or os.getenv('OPENAI_API_KEY')
    if not key:
        raise HTTPException(400, '请先在设置中保存 OpenAI API Key，或设置 OPENAI_API_KEY 后重启。')
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode('utf-8'),
                                 headers={'Authorization':'Bearer ' + key,
                                          'Content-Type':'application/json','Accept':'text/event-stream'})
    try:
        with transport.open(req, timeout=120) as res:
            for event in events(res):
                kind = event.get('type')
                if kind in ('response.output_text.delta', 'response.refusal.delta'):
                    yield event['delta']
                elif kind == 'response.completed':
                    return
                elif kind in ('error','response.failed','response.incomplete'):
                    raise HTTPException(502, 'OpenAI 未完成此次回复，请检查模型权限或稍后重试。')
        raise HTTPException(502, 'OpenAI 响应提前结束。')
    except urllib.error.HTTPError as exc:
        reason = {400:'请检查模型 ID 和输入模态。',401:'请检查 API Key。',403:'请检查项目权限。',
                  404:'该模型不可用，请检查模型 ID。',429:'请检查 API 额度或稍后重试。'}.get(exc.code,'请稍后重试。')
        raise HTTPException(502, f'OpenAI HTTP {exc.code}，{reason}') from exc
    except (OSError, ValueError, EOFError) as exc:
        raise HTTPException(502, '无法读取 OpenAI 响应，请检查网络连接。') from exc
