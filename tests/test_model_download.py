import io
import json
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize('last,success', [
    ({'status': 'success'}, True),
    ({'error': 'model not found'}, False),
    (None, False),
])
def test_model_pull_progress_and_terminal_state(monkeypatch, last, success):
    progress = {'status': 'pulling layer', 'total': 800, 'completed': 200}
    updates = [progress] + ([last] if last else [])

    @contextmanager
    def upstream(path, method, payload, timeout):
        assert (path, method, payload) == ('/api/pull', 'POST', {'model':'qwen3:4b', 'stream':True})
        yield io.BytesIO(b''.join((json.dumps(item) + '\n').encode() for item in updates))

    monkeypatch.setattr(main, 'open_ollama', upstream)
    client = TestClient(main.app)
    res = client.post('/api/models/pull', json={'model':'qwen3:4b', 'stream':True})
    events = [json.loads(line) for line in res.text.splitlines()]
    assert events[0] == progress
    if success:
        assert events[-1]['status'] == 'success'
    else:
        assert events[-1]['error']


def test_stream_pull_rejects_cloud():
    res = TestClient(main.app).post('/api/models/pull', json={'model':'qwen3:cloud', 'stream':True})
    assert res.status_code == 400


def test_catalog_models_use_local_pull_list_and_chat(monkeypatch):
    client = TestClient(main.app)
    catalog = client.get('/api/models/catalog').json()
    tags = {entry['tag'] for entry in catalog}
    assert len(tags) == len(catalog)
    assert {'gemma3:4b', 'llama3.2:3b', 'qwen3.5:2b'} <= tags
    assert all(main.local_model_tag(tag) for tag in tags)

    tag = 'gemma3:4b'
    def upstream(path, method='GET', payload=None, timeout=None):
        if path == '/api/tags':
            return {'models': [{'name': tag}, {'name': 'gemma3:1b', 'remote_host': 'remote'},
                               {'name': 'llama3.2:3b', 'remote_model': 'remote'}, {'name': 'other:latest'}]}
        if path == '/api/show':
            assert payload == {'model': tag}
            return {'capabilities': ['completion', 'vision']}
        assert path == '/api/pull' and payload['model'] == tag
        return {'status': 'success'}

    monkeypatch.setattr(main, 'request_ollama', upstream)
    assert [model['name'] for model in client.get('/api/models').json()['models']] == [tag]
    assert client.post('/api/models/pull', json={'model': tag}).json()['status'] == 'success'
    payload = main.chat_payload(main.ChatRequest(text='描述画面', model=tag, image='/9j/'))
    assert payload['model'] == tag and payload['messages'][-1]['images'] == ['/9j/']
