"""CPU-only Kokoro synthesis. Speaker IDs match the packaged ONNX metadata."""
import io
import threading
import wave

import numpy as np

from app import components

SPEAKERS = {
    'zf_xiaoxiao': (47, '晓晓 · 女声'), 'zf_xiaobei': (45, '晓贝 · 女声'),
    'zf_xiaoni': (46, '晓妮 · 女声'), 'zf_xiaoyi': (48, '晓伊 · 女声'),
    'zm_yunjian': (49, '云健 · 男声'), 'zm_yunxi': (50, '云希 · 男声'),
    'zm_yunxia': (51, '云夏 · 男声'), 'zm_yunyang': (52, '云扬 · 男声'),
}
_lock = threading.Lock()
_model = None


def model_dir():
    return components.location('kokoro') or components.managed_dir('kokoro')


def _load_model():
    import sherpa_onnx as so
    global _model
    if _model is None:
        folder = components.location('kokoro')
        if not folder:
            raise ValueError('请在模型管理中下载 Kokoro 朗读音色。')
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


def clean_kokoro_audio(samples, sample_rate):
    """Remove DC drift and the two narrow tones measured in the bundled vocoder."""
    # A symmetric FIR lets us cut these bands without shifting phrase boundaries.
    radius = max(1, round(0.016 * sample_rate))
    offsets = np.arange(-radius, radius + 1) / sample_rate
    window = np.hanning(len(offsets))
    window /= window.sum()
    rejected = window.copy()
    for hz in (4800, 9600):
        if hz < sample_rate / 2:
            rejected += 2 * window * np.cos(2 * np.pi * hz * offsets)
    kernel = -rejected.astype(np.float32)
    kernel[radius] += 1
    padded = np.pad(samples, radius, mode='edge')
    return np.convolve(padded, kernel, mode='valid')


def synthesize_pcm(text, speaker, speed):
    with _lock:
        audio = _load_model().generate(text, sid=SPEAKERS[speaker][0], speed=speed)
    samples = np.asarray(audio.samples, dtype=np.float32)
    if not samples.size:
        raise ValueError('这段文字未生成可播放的声音。')
    samples = clean_kokoro_audio(samples, audio.sample_rate)
    pcm = (np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes()
    return pcm, audio.sample_rate


def synthesize(text, speaker, speed):
    pcm, rate = synthesize_pcm(text, speaker, speed)
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, rate, 0, 'NONE', ''))
        wav.writeframes(pcm)
    return output.getvalue()
