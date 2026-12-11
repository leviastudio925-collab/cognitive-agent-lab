import io
import wave

import pytest
from fastapi.testclient import TestClient

from app import main
from app.natural_voice import SPEAKERS, model_dir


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
