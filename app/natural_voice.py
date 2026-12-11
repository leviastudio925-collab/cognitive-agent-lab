"""CPU-only Kokoro synthesis. Speaker IDs match the packaged ONNX metadata."""
import io
import os
from pathlib import Path
import sys
import threading
import wave

import numpy as np

MODEL_NAME = 'kokoro-int8-multi-lang-v1_0'
SPEAKERS = {
    'zf_xiaoxiao': (47, '晓晓 · 女声'), 'zf_xiaobei': (45, '晓贝 · 女声'),
    'zf_xiaoni': (46, '晓妮 · 女声'), 'zf_xiaoyi': (48, '晓伊 · 女声'),
    'zm_yunjian': (49, '云健 · 男声'), 'zm_yunxi': (50, '云希 · 男声'),
    'zm_yunxia': (51, '云夏 · 男声'), 'zm_yunyang': (52, '云扬 · 男声'),
}
_lock = threading.Lock()
_model = None


def model_dir():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / 'voices' / MODEL_NAME
    return Path(os.getenv('LOCALAPPDATA', Path.home())) / 'CognitiveAgentLab' / 'models' / MODEL_NAME


def _load_model():
    import sherpa_onnx as so
    global _model
    if _model is None:
        folder = model_dir()
        def file(name):
            return str(folder / name)
        config = so.OfflineTtsKokoroModelConfig(
            model=file('model.int8.onnx'), voices=file('voices.bin'), tokens=file('tokens.txt'),
            lexicon=','.join(file(n) for n in ('lexicon-zh.txt','lexicon-us-en.txt')))
        settings = so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=config, num_threads=3),
            rule_fsts=','.join(file(n) for n in ('date-zh.fst','phone-zh.fst','number-zh.fst')))
        if not settings.validate():
            raise RuntimeError('本地音色包不完整，请重新安装。')
        _model = so.OfflineTts(settings)
    return _model


def prepare_voice():
    with _lock:
        _load_model()


def synthesize(text, speaker, speed):
    with _lock:
        audio = _load_model().generate(text, sid=SPEAKERS[speaker][0], speed=speed)
    samples = np.asarray(audio.samples, dtype=np.float32)
    if not samples.size:
        raise ValueError('这段文字未生成可播放的声音。')
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, audio.sample_rate, 0, 'NONE', ''))
        wav.writeframes((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())
    return output.getvalue()
