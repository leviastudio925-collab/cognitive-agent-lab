"""Doubao via Volcengine Ark's Chat Completions endpoint."""
import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from app import cloud_api


router = APIRouter(prefix='/api/doubao', dependencies=[Depends(cloud_api.desktop_request)])
CREDENTIAL = 'CognitiveAgentLab/VolcengineArk'
ENV = 'ARK_API_KEY'
ENDPOINT = 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'
HISTORY_PREFIX = '豆包·方舟 / '
Model = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128,
                                        pattern=r'^(doubao-|ep-)[a-zA-Z0-9][a-zA-Z0-9._-]*$')]


@router.get('/key')
def status():
    saved = bool(cloud_api.windows_key(CREDENTIAL))
    return {'saved': saved, 'configured': saved or bool(os.getenv(ENV)),
            'can_save': os.name == 'nt', 'env': ENV}


@router.put('/key')
def set_key(body: cloud_api.CredentialInput):
    cloud_api.save_key(body, CREDENTIAL, 'Volcengine Ark', ENV)
    return status()


@router.delete('/key')
def remove_key():
    cloud_api.delete_key(CREDENTIAL)
    return status()


def response_payload(model, messages):
    payload = cloud_api.chat_payload(model, messages)
    # Use direct replies for the Seed 2.x presets. Other model families and
    # private endpoints may have their own controls or lack thinking support.
    if model.startswith('doubao-seed-2-'):
        payload['thinking'] = {'type': 'disabled'}
    return payload


def text_deltas(payload, timeout=120):
    key = cloud_api.windows_key(CREDENTIAL) or os.getenv(ENV)
    if not key:
        raise HTTPException(400, '请先在豆包设置中保存火山方舟 API Key，或设置 ARK_API_KEY 后重启。')
    yield from cloud_api.chat_deltas(
        payload, endpoint=ENDPOINT, key=key, service='豆包', timeout=timeout,
        errors={400: '请检查方舟模型 ID、接入点和输入类型。', 401: '请核对火山方舟 API Key。',
                403: '请检查方舟项目及模型权限。', 404: '模型或接入点不可用，请在方舟控制台核对 ID。',
                429: '请检查方舟额度或稍后重试。'})


class ConnectionCheck(BaseModel):
    model: Model


@router.post('/test')
def test_connection(body: ConnectionCheck):
    payload = response_payload(body.model, [{'role': 'user', 'content': '请只回复 OK'}])
    payload['max_tokens'] = 8
    if not ''.join(text_deltas(payload, timeout=30)).strip():
        raise HTTPException(502, '豆包未返回文字，请重试。')
    return {'ok': True}
