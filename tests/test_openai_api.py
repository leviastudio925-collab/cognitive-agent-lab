import base64
import io
import json
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app import main, openai_api


client = TestClient(main.app, base_url='http://127.0.0.1:8765')


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'DB', tmp_path/'test.sqlite')
    main.setup()
    monkeypatch.setattr(openai_api, 'windows_key', lambda: '')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)


def test_missing_key_and_cross_origin(cloud):
    assert not client.get('/api/openai/key').json()['configured']
    assert client.get('/api/openai/key', headers={'origin':'https://somewhere.invalid'}).status_code == 403
    req = {'model':'gpt-5.4-mini', 'text':'你好'}
    body = client.post('/api/openai/chat/stream', json=req).json()
    assert 'API Key' in body['error']
    assert main.events()['events'] == []


@pytest.mark.parametrize('completed', [False, True])
def test_cloud_image_and_stream(cloud, monkeypatch, completed):
    monkeypatch.setenv('OPENAI_API_KEY', 'unit-test-placeholder')
    png = base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'image-fixture').decode()
    main.save_reply(main.ChatRequest(model='qwen3:1.7b', text='offline only'), 'local answer', 0)
    main.save_reply(main.ChatRequest(model='gpt-5.4-mini', text='cloud history'), 'cloud answer', 0)
    def mock_open(req, timeout):
        assert req.full_url == 'https://api.openai.com/v1/responses'
        assert req.get_header('Authorization') == 'Bearer unit-test-placeholder'
        payload = json.loads(req.data)
        assert payload['store'] is False and payload['stream'] is True
        assert '面对面聊天' in payload['instructions']
        assert payload['input'][0] == {'role':'user','content':'cloud history'}
        assert len(payload['input']) == 3
        assert payload['input'][-1]['content'] == [
            {'type':'input_text','text':'看图'}, {'type':'input_image','image_url':'data:image/png;base64,'+png}]
        chunks=[{'type':'response.output_text.delta','delta':'这是一张图。'}]
        if completed:
            chunks.append({'type':'response.completed'})
        return io.BytesIO(b''.join(b'event: notification\ndata: '+json.dumps(event).encode()+b'\n\n' for event in chunks))
    monkeypatch.setattr(openai_api.transport, 'open', mock_open)
    req = {'model':'gpt-5.4-mini','text':'看图','microphone':True,'image':png,'dialogue_style':'xiaozhi'}
    res = client.post('/api/openai/chat/stream', json=req)
    events = [json.loads(line) for line in res.text.splitlines()]
    assert events[0] == {'delta':'这是一张图。'}
    if completed:
        assert events[-1]['done']
        assert main.events()['events'][-2]['source'] == 'camera+microphone'
    else:
        assert events[-1]['error']
        assert len(main.events()['events']) == 4


@pytest.mark.skipif(os.name != 'nt', reason='Uses Windows Credential Manager')
def test_manage_key_under_isolated_target(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setattr(openai_api, 'CREDENTIAL', 'CognitiveAgentLab/test-'+uuid.uuid4().hex)
    try:
        password = 'unit-test-placeholder'
        result = client.put('/api/openai/key', json={'key':password})
        assert result.json()['saved'] and password not in result.text
        assert openai_api.windows_key()==password
    finally:
        client.delete('/api/openai/key')
    assert not client.get('/api/openai/key').json()['configured']
