import io
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.natural_voice import SPEAKERS, clean_kokoro_audio, model_dir


def test_switch_back_to_cuda_releases_cpu_runner(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB', tmp_path / 'memory.sqlite')
    monkeypatch.setattr(main, 'cpu_models', set())
    main.setup()
    calls = []
    def engine(path, method='GET', payload=None, **kwargs):
        calls.append((path, payload))
        return {'message': {'content':'OK'}}
    monkeypatch.setattr(main, 'request_ollama', engine)
    for enabled in (False, True):
        main.chat(main.ChatRequest(model='qwen3:1.7b', text='Hi', cuda=enabled))
    assert [path for path, _ in calls] == ['/api/show','/api/chat','/api/show','/api/generate','/api/chat']
    assert calls[1][1]['options']['num_gpu'] == 0
    assert calls[3][1]['keep_alive'] == 0
    assert 'num_gpu' not in calls[4][1]['options']


@pytest.mark.skipif(not (model_dir()/'model.int8.onnx').exists(), reason='Kokoro model not staged')
def test_offline_speakers():
    client = TestClient(main.app)
    assert set(SPEAKERS) <= {v['id'] for v in client.get('/api/voices').json()['voices']}
    clips = []
    for voice in ['zf_xiaoxiao','zm_yunxi']:
        response = client.post('/api/speech', json={'voice':voice,'text':'你好，今天过得怎么样？'})
        assert response.status_code == 200
        with wave.open(io.BytesIO(response.content)) as wav:
            assert wav.getframerate() == 24000 and wav.getnframes() > 1000
        clips.append(response.content)
    assert clips[0] != clips[1]
    assert client.post('/api/speech',json={'voice':'missing','text':'你好'}).status_code == 400


def test_dialogue_style_is_opt_in_and_scoped_to_each_turn(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'DB', tmp_path / 'conversation.sqlite')
    main.setup()
    monkeypatch.setattr(main, 'request_ollama', lambda *args, **kwargs: {})
    req = main.ChatRequest(model='qwen3:1.7b', text='聊聊音乐', system='用中文回复')
    def prompt(request):
        return main.chat_payload(request)['messages'][0]['content']

    standard = prompt(req)
    natural = prompt(req.model_copy(update={'dialogue_style': 'xiaozhi', 'microphone': True}))
    assert '面对面聊天' in natural and 'natural pauses' in natural
    assert '用中文回复' in natural and 'uncertain inference' in natural
    assert '面对面聊天' not in standard
    assert prompt(req) == standard
    invalid = TestClient(main.app).post('/api/chat', json={**req.model_dump(), 'dialogue_style': 'unknown'})
    assert invalid.status_code == 422


def test_kokoro_cleanup_rejects_tones_preserves_voice_and_timing():
    sr = 24000
    t = np.arange(sr, dtype=np.float64) / sr
    def tone(hz):
        return np.sin(2 * np.pi * hz * t)

    voice = 0.24 * tone(180) + 0.12 * tone(2300) + 0.03 * tone(7000)
    noise = 0.04 + 0.03 * tone(18) + 0.025 * tone(4800) + 0.045 * tone(9600)
    result = clean_kokoro_audio((voice + noise).astype(np.float32), sr)
    assert result.shape == voice.shape
    interior = slice(sr // 10, -sr // 10)
    residual = (result - voice)[interior]
    assert np.sqrt(np.mean(residual**2)) < 0.005
    assert np.array_equal(clean_kokoro_audio(np.zeros(12, dtype=np.float32), sr), np.zeros(12))
