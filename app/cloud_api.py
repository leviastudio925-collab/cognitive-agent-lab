"""Shared desktop-only credentials and server-sent event transport."""
from http.client import HTTPException as HTTPProtocolError
import json
import os
import re
import urllib.error
import urllib.request

from fastapi import HTTPException, Request
from pydantic import BaseModel, SecretStr


def desktop_request(request: Request):
    host = request.headers.get('host', '')
    origin = request.headers.get('origin')
    if (host not in ('127.0.0.1:8765', 'localhost:8765') or
            (origin is not None and origin != 'http://' + host) or
            request.headers.get('sec-fetch-site') == 'cross-site'):
        raise HTTPException(403, '请从本地工作台访问在线模型设置和对话。')


def windows_key(target):
    if os.name != 'nt':
        return ''
    import pywintypes
    import win32cred
    try:
        blob = win32cred.CredRead(target, win32cred.CRED_TYPE_GENERIC)['CredentialBlob']
    except pywintypes.error as exc:
        if exc.winerror == 1168:
            return ''
        raise HTTPException(503, 'Windows 凭据管理器暂时不可用。') from exc
    return blob.decode('utf-16-le')


class CredentialInput(BaseModel):
    key: SecretStr


def save_key(body: CredentialInput, target, name, env):
    if os.name != 'nt':
        raise HTTPException(400, f'请在启动前设置 {env} 环境变量。')
    import win32cred
    value = body.key.get_secret_value().strip()
    if not re.fullmatch(r'[\x21-\x7e]{12,1024}', value):
        raise HTTPException(400, '密钥格式无效。')
    try:
        win32cred.CredWrite({'Type':win32cred.CRED_TYPE_GENERIC, 'TargetName':target,
                             'CredentialBlob':value, 'UserName':name,
                             'Persist':win32cred.CRED_PERSIST_LOCAL_MACHINE}, 0)
    except OSError as exc:
        raise HTTPException(503, '保存 Windows 凭据失败。') from exc


def delete_key(target):
    if windows_key(target):
        import win32cred
        try:
            win32cred.CredDelete(target, win32cred.CRED_TYPE_GENERIC)
        except OSError as exc:
            raise HTTPException(503, '移除 Windows 凭据失败。') from exc


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


transport = urllib.request.build_opener(NoRedirect())


def event_data(response):
    lines = []
    for line in response:
        line = line.rstrip(b'\r\n')
        if line.startswith(b'data:'):
            lines.append(line[5:].lstrip())
        elif not line and lines:
            yield b'\n'.join(lines)
            lines.clear()
    if lines:
        yield b'\n'.join(lines)


def chat_payload(model, messages):
    inputs = []
    for msg in messages:
        content = msg['content']
        if msg.get('images'):
            raw = msg['images'][0]
            mime = 'image/jpeg' if raw.startswith('/9j/') else 'image/png'
            content = [{'type': 'image_url', 'image_url': {'url': f'data:{mime};base64,{raw}'}},
                       {'type': 'text', 'text': content}]
        inputs.append({'role': msg['role'], 'content': content})
    return {'model': model, 'messages': inputs, 'stream': True}


def chat_deltas(payload, *, endpoint, key, service, timeout, errors):
    """Read a Chat Completions stream and forward only the visible reply."""
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Authorization': 'Bearer ' + key.strip(), 'Content-Type': 'application/json',
                 'Accept': 'text/event-stream'})
    try:
        with transport.open(request, timeout=timeout) as response:
            for data in event_data(response):
                if data.strip() == b'[DONE]':
                    return
                event = json.loads(data)
                if 'error' in event or event.get('code'):
                    raise HTTPException(502, f'{service}未完成此次回复，请检查模型权限或稍后重试。')
                if not event.get('choices'):  # Usage-only event
                    continue
                choice = event['choices'][0]
                if choice.get('finish_reason') not in (None, 'null', 'stop'):
                    raise HTTPException(502, f'{service}回复被截断，请缩短问题或调整输入内容。')
                text = (choice.get('delta') or {}).get('content')
                if isinstance(text, str) and text:
                    yield text
        raise HTTPException(502, f'{service}回复流提前结束，请重试。')
    except urllib.error.HTTPError as exc:
        reason = errors.get(exc.code, '请稍后重试。')
        raise HTTPException(502, f'{service} HTTP {exc.code}，{reason}') from exc
    except (OSError, HTTPProtocolError, ValueError, TypeError, AttributeError, KeyError) as exc:
        raise HTTPException(502, f'无法读取{service}响应，请检查网络连接。') from exc
