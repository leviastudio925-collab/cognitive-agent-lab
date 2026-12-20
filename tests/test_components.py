import hashlib
import io
import time
from threading import Event

from fastapi.testclient import TestClient

from app import components, main, stream_voice


def test_unconfigured_desktop_starts_without_downloading(tmp_path, monkeypatch):
    monkeypatch.setenv('CAL_COMPONENT_DIR', str(tmp_path))
    monkeypatch.setattr(components, 'ROOT', tmp_path)
    monkeypatch.setattr(main.app.state, 'engine', object(), raising=False)
    client = TestClient(main.app, base_url='http://127.0.0.1:8765')
    assert client.get('/api/models').json() == {'models': [], 'needs_engine': True}
    assert client.get('/api/health').json()['needs_engine']
    assert client.get('/api/voices').json()['voices'][0]['id'] == 'system'
    assert client.post('/api/components/engine/download', headers={'origin':'https://foreign.example'}).status_code == 403
    assert client.post('/api/components/unknown/download', headers={'origin':'http://127.0.0.1:8765'}).status_code == 404
    assert not list(tmp_path.iterdir())


def test_pause_resume_and_verify_before_activation(tmp_path, monkeypatch):
    key = 'zipformer'
    payload = b'123456789'
    item = {'name':'weights', 'bytes':len(payload), 'sha256':hashlib.sha256(payload).hexdigest()}
    pack = {'directory':'test', 'source':'https://example.org/', 'files':[item]}
    monkeypatch.setattr(components, 'CATALOG', {key:pack})
    monkeypatch.setattr(components, 'ROOT', tmp_path)
    monkeypatch.setenv('CAL_COMPONENT_DIR', str(tmp_path))
    monkeypatch.setattr(components, '_jobs', {})
    monkeypatch.setattr(components, '_cancellations', {})
    client = TestClient(main.app, base_url='http://localhost:8765', headers={'origin':'http://localhost:8765'})
    start = '/api/components/zipformer/download'
    attempts = []
    receiving = Event()
    release = Event()

    class Response(io.BytesIO):
        status = 200
        def read(self, size):
            if len(attempts) == 1:
                receiving.set()
                assert release.wait(5)
                return super().read(4)
            return super().read(size)

    def remote(request, timeout):
        attempts.append(request.get_header('Range'))
        if len(attempts) == 2:
            response = Response(payload[4:-1] + b'x')
            response.status = 206
            response.headers = {'Content-Range':'bytes 4-8/9'}
            return response
        return Response(payload)

    def wait_for(state):
        for _ in range(100):
            if client.get('/api/components').json()['components'][0]['state'] == state:
                return
            time.sleep(.02)
        raise AssertionError(components._jobs)

    monkeypatch.setattr(components.urllib.request, 'urlopen', remote)
    client.post(start)
    assert receiving.wait(5)
    client.post(start)
    client.post('/api/components/zipformer/pause')
    release.set()
    wait_for('paused')
    assert components.location(key) is None
    client.post(start)
    wait_for('error')
    assert components.location(key) is None
    client.post(start)
    wait_for('installed')
    assert attempts == [None, 'bytes=4-', None]
    assert (components.location(key) / 'weights').read_bytes() == payload


def test_missing_stream_model_returns_actionable_error(tmp_path, monkeypatch):
    monkeypatch.setattr(stream_voice, '_recognizer', None)
    monkeypatch.setattr(stream_voice, 'stream_model_dir', lambda: tmp_path)
    client = TestClient(main.app, base_url='http://localhost:8765')
    headers = {'origin': 'http://localhost:8765', 'host': 'localhost:8765'}
    with client.websocket_connect('/api/voice/listen', headers=headers) as socket:
        socket.send_json({'rate':16000})
        assert 'Zipformer' in socket.receive_json()['error']
