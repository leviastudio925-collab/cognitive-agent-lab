import io
import json
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize('complete', [True, False])
def test_stream_requires_completion_to_save_turn(tmp_path, monkeypatch, complete):
    monkeypatch.setattr(main, 'DB', tmp_path / 'stream.sqlite')
    main.setup()
    monkeypatch.setattr(main, 'request_ollama', lambda *args, **kwargs: {})
    parts = [
        {'message': {'thinking': 'internal note', 'content': ''}},
        {'message': {'content': '你好，'}},
        {'message': {'content': '我是本地助手。'}},
    ]
    if complete:
        parts.append({'done': True})

    @contextmanager
    def upstream(path, method, payload, timeout):
        assert path == '/api/chat' and payload['stream'] is True
        yield io.BytesIO(b''.join((json.dumps(p) + '\n').encode() for p in parts))

    monkeypatch.setattr(main, 'open_ollama', upstream)
    client = TestClient(main.app)
    response = client.post('/api/chat/stream', json={
        'text':'你好', 'model':'qwen3:1.7b', 'microphone':True})
    assert response.status_code == 200
    frames = [json.loads(line) for line in response.text.splitlines()]
    assert frames[:-1] == [{'delta':'你好，'}, {'delta':'我是本地助手。'}]
    events = main.events()['events']
    if complete:
        assert frames[-1]['done']
        assert [(e['source'], e['content']) for e in events] == [
            ('microphone','你好'), ('model_output','你好，我是本地助手。')]
    else:
        assert 'error' in frames[-1]
        assert events == []
