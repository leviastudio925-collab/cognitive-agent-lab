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
