import base64
from dataclasses import replace
import io
import json
import os
import urllib.error
import uuid

import pytest
from fastapi.testclient import TestClient

from app import cloud_api, main, qwen_api


client = TestClient(main.app, base_url='http://127.0.0.1:8765')
chat = '/api/qwen/chat/stream'
request_body = {'model': 'qwen3.5-flash', 'text': '你好'}
secret = 'unit-test-placeholder'


@pytest.fixture(autouse=True)
def sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'DB', tmp_path / 'lab.sqlite3')
    main.setup()
    for region, service in qwen_api.SERVICES.items():
        isolated = replace(service, target='CognitiveAgentLab/test-' + uuid.uuid4().hex)
        monkeypatch.setitem(qwen_api.SERVICES, region, isolated)
        monkeypatch.delenv(service.env, raising=False)
    monkeypatch.setenv('OPENAI_API_KEY', 'not-for-qwen')
    def unexpected(*args, **kwargs):
        pytest.fail('unexpected network request')
    monkeypatch.setattr(cloud_api.transport, 'open', unexpected)
    monkeypatch.setattr(main, 'request_ollama', unexpected)


def sse(*chunks):
    def encode(value):
        return (value if isinstance(value, str) else json.dumps(value)).encode()
    return io.BytesIO(b': keepalive\r\n\r\n' + b''.join(b'data: ' + encode(c) + b'\r\n\r\n' for c in chunks))


def delta(text):
    return {'choices': [{'delta': {'content': text}}]}


def frames(response):
    return [json.loads(line) for line in response.text.splitlines()]


def test_requires_separate_credentials_and_local_origin():
    assert not client.get('/api/qwen/key').json()['configured']
    assert 'API Key' in client.post(chat, json=request_body).json()['error']
    assert client.get('/api/qwen/key', headers={'origin': 'https://invalid.example'}).status_code == 403
    assert client.post(chat, json=request_body, headers={'sec-fetch-site': 'cross-site'}).status_code == 403
    assert client.post(chat, json=dict(request_body, region='invalid.example')).status_code == 422
    assert client.post(chat, json=dict(request_body, model='qwen3:1.7b')).status_code == 422
    assert not main.events()['events']


@pytest.mark.skipif(os.name != 'nt', reason='Uses Windows Credential Manager')
def test_separate_regional_credentials():
    url = '/api/qwen/key'
    try:
        res = client.put(url, json={'key': secret})
        assert res.json()['saved'] and secret not in res.text
        assert cloud_api.windows_key(qwen_api.SERVICES['cn-beijing'].target) == secret
        assert not client.get(url + '?region=ap-southeast-1').json()['configured']
    finally:
        client.delete(url)
    assert not client.get(url).json()['configured']


def test_vision_stream_and_history_isolation(monkeypatch):
    monkeypatch.setenv('DASHSCOPE_API_KEY', secret)
    monkeypatch.setenv('DASHSCOPE_INTL_API_KEY', 'international-test')
    main.save_reply(main.ChatRequest(model='qwen3.5-flash', text='local'), 'local reply', 0)
    main.save_reply(main.ChatRequest(model='gpt-5.4-mini', text='GPT'), 'GPT reply', 0)
    requests = []
    def mock(req, timeout):
        requests.append(req)
        return sse({'choices': [{'delta': {'reasoning_content': 'hidden'}}]},
                   delta('你'), delta('好'), {'choices': [{'delta': {}, 'finish_reason': 'stop'}]},
                   {'choices': [], 'usage': {}}, '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    png = base64.b64encode(b'\x89PNG\r\n\x1a\nmock').decode()
    result = client.post(chat, json=dict(request_body, image=png, microphone=True, dialogue_style='xiaozhi'))
    assert result.headers['content-type'].startswith('application/x-ndjson')
    assert frames(result)[:2] == [{'delta': '你'}, {'delta': '好'}]
    assert frames(result)[-1]['done']
    first = requests[0]
    assert first.full_url == 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions'
    assert first.get_header('Authorization') == 'Bearer ' + secret
    data = json.loads(first.data)
    assert data['stream'] and not data['enable_thinking']
    assert data['model'] == 'qwen3.5-flash'
    system, user = data['messages']
    assert system['role'] == 'system' and '面对面聊天' in system['content']
    assert user['content'] == [{'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + png}},
                               {'type': 'text', 'text': '你好'}]
    assert main.events()['events'][-2]['source'] == 'camera+microphone'
    assert main.events()['events'][-1]['content'] == '你好'
    client.post(chat, json=dict(request_body, model='qwen3.5-plus'))
    assert [m['content'] for m in json.loads(requests[1].data)['messages'][1:-1]] == ['你好', '你好']
    client.post(chat, json=dict(request_body, region='ap-southeast-1'))
    assert len(json.loads(requests[2].data)['messages']) == 2
    assert requests[2].full_url == 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions'
    assert requests[2].get_header('Authorization') == 'Bearer international-test'
    local = main.chat_messages(main.ChatRequest(model='qwen3:1.7b', text='test'))
    assert [m['content'] for m in local[1:-1]] == ['local', 'local reply']


@pytest.mark.parametrize('last', [None, {'error': {'message': secret}}, 'invalid',
                                  {'choices': [{'finish_reason': 'length'}]}])
def test_no_partial_history_on_failure(last, monkeypatch):
    monkeypatch.setenv('DASHSCOPE_API_KEY', secret)
    def mock(*args, **kwargs):
        return sse(delta('partial')) if last is None else sse(delta('partial'), last, '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    res = client.post(chat, json=request_body)
    assert frames(res)[-1]['error'] and secret not in res.text
    assert not main.events()['events']


def test_connection_check_never_sends_history(monkeypatch):
    monkeypatch.setenv('DASHSCOPE_API_KEY', secret)
    main.save_reply(main.ChatRequest(model='百炼·北京 / qwen3.5-flash', text='private'), 'private', 0)
    def mock(req, timeout):
        payload = json.loads(req.data)
        assert payload['messages'] == [{'role': 'user', 'content': '请只回复 OK'}]
        assert payload['max_tokens'] == 8
        return sse(delta('OK'), '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    settings = {'model': 'qwen3-vl-plus', 'region': 'cn-beijing'}
    assert client.post('/api/qwen/test', json=settings).json()['ok']
    def reject(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 401, secret, {}, io.BytesIO())
    monkeypatch.setattr(cloud_api.transport, 'open', reject)
    res = client.post('/api/qwen/test', json=settings)
    assert res.status_code == 502 and '401' in res.text and secret not in res.text
    assert len(main.events()['events']) == 2
