"""Qwen through Alibaba Cloud Model Studio's regional DashScope endpoints."""
from dataclasses import dataclass
import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import cloud_api

router = APIRouter(prefix='/api/qwen', dependencies=[Depends(cloud_api.desktop_request)])
Region = Literal['cn-beijing', 'ap-southeast-1']
Model = Literal['qwen3.5-flash', 'qwen3.5-plus', 'qwen3-vl-plus']


@dataclass(frozen=True)
class Service:
    host: str
    env: str
    target: str
    label: str


SERVICES = {
    'cn-beijing': Service('dashscope.aliyuncs.com', 'DASHSCOPE_API_KEY',
                          'CognitiveAgentLab/DashScope/Beijing', '北京'),
    'ap-southeast-1': Service('dashscope-intl.aliyuncs.com', 'DASHSCOPE_INTL_API_KEY',
                              'CognitiveAgentLab/DashScope/Singapore', '新加坡'),
}


@router.get('/key')
def status(region: Region = 'cn-beijing'):
    service = SERVICES[region]
    saved = bool(cloud_api.windows_key(service.target))
    return {'saved': saved, 'configured': saved or bool(os.getenv(service.env)),
            'can_save': os.name == 'nt', 'env': service.env}


@router.put('/key')
def set_key(body: cloud_api.CredentialInput, region: Region = 'cn-beijing'):
    service = SERVICES[region]
    cloud_api.save_key(body, service.target, 'DashScope', service.env)
    return status(region)


@router.delete('/key')
def remove_key(region: Region = 'cn-beijing'):
    cloud_api.delete_key(SERVICES[region].target)
    return status(region)


def response_payload(model, messages):
    return {**cloud_api.chat_payload(model, messages), 'enable_thinking': False}


def text_deltas(payload, region, timeout=120):
    service = SERVICES[region]
    key = cloud_api.windows_key(service.target) or os.getenv(service.env)
    if not key:
        raise HTTPException(400, f'请先保存百炼{service.label}地域的 API Key，或设置 {service.env} 后重启。')
    yield from cloud_api.chat_deltas(
        payload, endpoint=f'https://{service.host}/compatible-mode/v1/chat/completions',
        key=key, service='百炼' + service.label, timeout=timeout,
        errors={400: '请检查模型和输入内容。', 401: '请核对 API Key 及其所属地域。',
                403: '请检查百炼服务和模型权限。', 404: '当前地域或账号不支持该模型。',
                429: '请检查额度或稍后重试。'})


class TestConnection(BaseModel):
    region: Region
    model: Model


@router.post('/test')
def test_connection(body: TestConnection):
    payload = response_payload(body.model, [{'role': 'user', 'content': '请只回复 OK'}])
    payload['max_tokens'] = 8
    if not ''.join(text_deltas(payload, body.region, timeout=20)).strip():
        raise HTTPException(502, '百炼未返回文字，请重试。')
    return {'ok': True}
