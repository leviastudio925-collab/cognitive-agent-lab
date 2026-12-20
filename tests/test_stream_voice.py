"""Exercise incremental recognition and synthesis over the desktop socket protocol."""
import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main, stream_voice

client = TestClient(main.app, base_url='http://127.0.0.1:8765')
origin = {'origin': 'http://127.0.0.1:8765', 'host': '127.0.0.1:8765'}


def test_socket_denies_foreign_origin():
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('/api/voice/listen', headers={**origin, 'origin':'https://example.org'}):
            pass


def test_recognition_yields_partial_then_one_final(monkeypatch):
    class Recognizer:
        def create_stream(self):
            return object()
    monkeypatch.setattr(stream_voice, 'recognizer', Recognizer)
    calls = []
    def decode(rec, stream, samples, rate, finish=False):
        calls.append((len(samples), rate, finish))
        return ('你好' if finish else '你', False)
    monkeypatch.setattr(stream_voice, 'decode', decode)
    with client.websocket_connect('/api/voice/listen', headers=origin) as ws:
        ws.send_json({'rate':48000,'auto':False})
        assert ws.receive_json()['ready']
        ws.send_bytes(bytes(7680))
        assert ws.receive_json() == {'partial':'你'}
        ws.send_json({'finish':True})
        assert ws.receive_json() == {'final':'你好'}
        assert ws.receive()['type'] == 'websocket.close'
    assert calls == [(3840,48000,False), (19200,48000,True)]


def test_pcm_available_before_text_input_finishes(monkeypatch):
    pcm = np.array([50, -50, 33], dtype='<i2').tobytes()
    monkeypatch.setattr(stream_voice, 'synthesize_pcm', lambda *args: (pcm, 24000))
    with client.websocket_connect('/api/voice/speak', headers=origin) as ws:
        ws.send_json({'voice':'zf_xiaoxiao', 'speed':1})
        assert ws.receive_json()['ready']
        for phrase in ['等一下。', '听见了。']:
            ws.send_json({'text':phrase})
            assert ws.receive_json() == {'rate':24000}
            assert ws.receive_bytes() == pcm
        ws.send_json({'finish':True})
        assert ws.receive_json() == {'done':True}


def test_invalid_asr_session_releases_slot():
    for _ in range(2):
        with client.websocket_connect('/api/voice/listen', headers=origin) as ws:
            ws.send_json({'rate':400000})
            assert '采样率' in ws.receive_json()['error']
