"""Optional cloud inference through the OpenAI Responses API."""
import json
import os
import re
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException

from app import cloud_api
from app.cloud_api import CredentialInput, desktop_request, transport

CREDENTIAL = 'CognitiveAgentLab/OpenAI'
ENDPOINT = 'https://api.openai.com/v1/responses'
router = APIRouter(prefix='/api/openai', dependencies=[Depends(desktop_request)])


def windows_key():
    return cloud_api.windows_key(CREDENTIAL)


def key_status():
    saved = bool(windows_key())
    return {'saved':saved, 'configured':saved or bool(os.getenv('OPENAI_API_KEY')),
            'can_save':os.name == 'nt'}


@router.get('/key')
def status():
    return key_status()


@router.put('/key')
def set_key(body: CredentialInput):
    cloud_api.save_key(body, CREDENTIAL, 'OpenAI', 'OPENAI_API_KEY')
    return key_status()


@router.delete('/key')
def remove_key():
    cloud_api.delete_key(CREDENTIAL)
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


def text_deltas(payload):
    key = windows_key() or os.getenv('OPENAI_API_KEY')
    if not key:
        raise HTTPException(400, '请先在设置中保存 OpenAI API Key，或设置 OPENAI_API_KEY 后重启。')
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode('utf-8'),
                                 headers={'Authorization':'Bearer ' + key,
                                          'Content-Type':'application/json','Accept':'text/event-stream'})
    try:
        with transport.open(req, timeout=120) as res:
            for data in cloud_api.event_data(res):
                event = json.loads(data)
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
