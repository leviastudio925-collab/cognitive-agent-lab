import base64
import io
import json
import os
import urllib.error
import uuid

import pytest
from fastapi.testclient import TestClient

from app import cloud_api, doubao_api, main


client = TestClient(main.app, base_url='http://127.0.0.1:8765')
chat_url = '/api/doubao/chat/stream'
key_url = '/api/doubao/key'
lite = 'doubao-seed-2-1-lite-260915'
secret = 'ark-unit-test-placeholder'


@pytest.fixture(autouse=True)
def sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'DB', tmp_path/'test.sqlite')
    main.setup()
    monkeypatch.setattr(doubao_api, 'CREDENTIAL', 'CognitiveAgentLab/test-' + uuid.uuid4().hex)
    monkeypatch.delenv('ARK_API_KEY', raising=False)
    monkeypatch.setenv('DASHSCOPE_API_KEY', 'wrong-service')
    monkeypatch.setenv('OPENAI_API_KEY', 'wrong-service')
    def unexpected(*args, **kwargs):
        pytest.fail('unexpected network request')
    monkeypatch.setattr(main, 'request_ollama', unexpected)
    monkeypatch.setattr(cloud_api.transport, 'open', unexpected)


def sse(*chunks):
    def encoded(value):
        return (value if isinstance(value, str) else json.dumps(value)).encode()
    return io.BytesIO(b': keep-alive\r\n\r\n' + b''.join(
        b'data: ' + encoded(chunk) + b'\r\n\r\n' for chunk in chunks))


def delta(text):
    return {'choices': [{'delta': {'content': text}, 'finish_reason': None}]}


def test_doubao_requires_own_key_and_local_origin():
    assert not client.get(key_url).json()['configured']
    request = {'model': lite, 'text': 'hi'}
    assert 'API Key' in client.post(chat_url, json=request).json()['error']
    assert client.get(key_url, headers={'origin': 'https://example.invalid'}).status_code == 403
    assert client.post(chat_url, json=request, headers={'sec-fetch-site': 'cross-site'}).status_code == 403
    assert client.post('/api/doubao/test', json={'model': lite}, headers={'host': 'invalid.test'}).status_code == 403
    assert not main.events()['events']


@pytest.mark.skipif(os.name != 'nt', reason='Windows Credential Manager')
def test_windows_credential():
    try:
        response = client.put(key_url, json={'key': secret})
        assert response.json()['saved'] and secret not in response.text
        assert cloud_api.windows_key(doubao_api.CREDENTIAL) == secret
        assert secret not in client.get(key_url).text
    finally:
        client.delete(key_url)
    assert not client.get(key_url).json()['configured']


@pytest.mark.parametrize('model', ['gpt-5', 'qwen3:1.7b', 'ep-', 'https://invalid.test', 'ep-123/key'])
def test_reject_invalid_model_or_address(model, monkeypatch):
    monkeypatch.setenv('ARK_API_KEY', secret)
    assert client.post(chat_url, json={'model': model, 'text': 'hello'}).status_code == 422
    assert client.post('/api/doubao/test', json={'model': model}).status_code == 422


def test_doubao_stream_and_history(monkeypatch):
    monkeypatch.setenv('ARK_API_KEY', secret)
    for model in ('qwen3:1.7b', 'gpt-5.4-mini', '百炼·北京 / qwen3.5-flash'):
        main.save_reply(main.ChatRequest(model=model, text='private'), 'private', 0)
    requests = []
    def mock(req, timeout):
        assert req.full_url == 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'
        assert req.get_header('Authorization') == 'Bearer ' + secret
        requests.append(json.loads(req.data))
        return sse({'choices': [{'delta': {'reasoning_content': 'hidden'}}]},
                   delta('你'), delta('好'), {'choices': [{'delta': {}, 'finish_reason': 'stop'}]},
                   {'choices': [], 'usage': {}}, '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    image = base64.b64encode(b'\xff\xd8\xffmockimage').decode()
    response = client.post(chat_url, json={'model': lite, 'image': image, 'text': '看图',
                                           'microphone': True, 'dialogue_style': 'xiaozhi'})
    frames = [json.loads(line) for line in response.text.splitlines()]
    assert frames[:2] == [{'delta': '你'}, {'delta': '好'}] and frames[-1]['done']
    first = requests[0]
    assert first['model'] == lite and first['stream'] is True
    assert first['thinking'] == {'type': 'disabled'} and 'enable_thinking' not in first
    system, user = first['messages']
    assert system['role'] == 'system' and '面对面聊天' in system['content']
    assert user['content'] == [
        {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + image}},
        {'type': 'text', 'text': '看图'}]
    assert main.events()['events'][-2]['source'] == 'camera+microphone'
    assert main.events()['events'][-1]['content'] == '你好'
    client.post(chat_url, json={'model': 'doubao-seed-2-1-pro-260915', 'text': '继续'})
    assert [m['content'] for m in requests[1]['messages'][1:-1]] == ['看图', '你好']
    client.post(chat_url, json={'model': lite, 'text': '新对话', 'mode': 'vision'})
    assert len(requests[2]['messages']) == 2
    request = main.ChatRequest(model='qwen3:1.7b', text='local')
    for prefix in (None, 'gpt-', '百炼·北京 / '):
        assert [m['content'] for m in main.chat_messages(request, prefix)[1:-1]] == ['private', 'private']


def test_connection_with_custom_endpoint(monkeypatch):
    monkeypatch.setenv('ARK_API_KEY', secret)
    def mock(req, timeout):
        payload = json.loads(req.data)
        assert payload['messages'] == [{'role': 'user', 'content': '请只回复 OK'}]
        assert payload['model'] == 'ep-20261213000000-test'
        assert payload['max_tokens'] == 8
        return sse(delta('OK'), '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    res = client.post('/api/doubao/test', json={'model': 'ep-20261213000000-test'})
    assert res.json() == {'ok': True}
    assert not main.events()['events']


@pytest.mark.parametrize('error', ['http', 'sse', 'partial', 'length'])
def test_failures_do_not_save_partial_output_or_leak_keys(monkeypatch, error):
    monkeypatch.setenv('ARK_API_KEY', secret)
    def mock(req, timeout):
        if error == 'http':
            raise urllib.error.HTTPError(req.full_url, 401, secret, {}, io.BytesIO())
        if error == 'partial':
            return sse(delta('hello'))
        if error == 'length':
            return sse(delta('hello'), {'choices': [{'finish_reason': 'length'}]}, '[DONE]')
        return sse(delta('hello'), {'error': {'message': secret}}, '[DONE]')
    monkeypatch.setattr(cloud_api.transport, 'open', mock)
    res = client.post(chat_url, json={'model': lite, 'text': '问候'})
    assert json.loads(res.text.splitlines()[-1])['error'] and secret not in res.text
    assert '豆包' in res.text
    assert not main.events()['events']
