"""Local full-duplex voice connections for the desktop workbench."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import threading

import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app import components
from app.natural_voice import SPEAKERS, synthesize_pcm
from app.speech import slots as tts_slots

router = APIRouter()
asr_slot = threading.BoundedSemaphore(1)
_recognizer = None


def stream_model_dir():
    return components.location('zipformer') or components.managed_dir('zipformer')


def recognizer():
    global _recognizer
    if _recognizer is None:
        folder = stream_model_dir()
        paths = {part: str(folder / f'{part}-epoch-99-avg-1.int8.onnx')
                 for part in ('encoder', 'decoder', 'joiner')}
        paths['tokens'] = str(folder / 'tokens.txt')
        if not all(Path(path).is_file() for path in paths.values()):
            raise ValueError('请在模型管理中下载 Zipformer 流式识别模型。')
        import sherpa_onnx as so
        _recognizer = so.OnlineRecognizer.from_transducer(
            **paths, num_threads=2, enable_endpoint_detection=True,
            rule2_min_trailing_silence=0.65, rule3_min_utterance_length=20)
    return _recognizer


@asynccontextmanager
async def voice_connection(ws, slots):
    host = ws.headers.get('host', '')
    origin = ws.headers.get('origin')
    if ws.url.hostname not in ('127.0.0.1', 'localhost', '::1') or origin != 'http://' + host:
        await ws.close(code=1008)
        yield False
        return
    await ws.accept()
    if not slots.acquire(blocking=False):
        await ws.send_json({'error': '语音服务正忙，请稍后重试。'})
        await ws.close(code=1013)
        yield False
        return
    try:
        yield True
        await ws.close()
    except (WebSocketDisconnect, OSError):
        pass
    except (ValueError, RuntimeError, ImportError, asyncio.TimeoutError) as exc:
        try:
            await ws.send_json({'error': str(exc) or '语音连接已超时。'})
            await ws.close(code=1008)
        except (WebSocketDisconnect, RuntimeError, OSError):
            pass
    finally:
        slots.release()


async def packet(ws):
    message = await asyncio.wait_for(ws.receive(), timeout=120)
    if message['type'] == 'websocket.disconnect':
        raise WebSocketDisconnect(message.get('code', 1000))
    if message.get('bytes') is not None:
        return message['bytes']
    data = message.get('text', '')
    if len(data) > 8000:
        raise ValueError('语音消息过长。')
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError('语音消息格式无效。')
    return value


def decode(rec, stream, samples, rate, finish=False):
    stream.accept_waveform(rate, samples)
    if finish:
        stream.input_finished()
    while rec.is_ready(stream):
        rec.decode_stream(stream)
    return rec.get_result(stream).strip(), rec.is_endpoint(stream)


@router.websocket('/api/voice/listen')
async def listen(ws: WebSocket):
    async with voice_connection(ws, asr_slot) as accepted:
        if not accepted:
            return
        config = await packet(ws)
        if not isinstance(config, dict) or type(config.get('rate')) is not int or not 8000 <= config['rate'] <= 192000:
            raise ValueError('麦克风采样率无效。')
        rate = config['rate']
        auto = config.get('auto') is True
        rec = await run_in_threadpool(recognizer)
        stream = rec.create_stream()
        await ws.send_json({'ready': True})
        previous = ''
        count = 0
        while True:
            value = await packet(ws)
            if isinstance(value, dict):
                if value.get('finish') is True:
                    break
                raise ValueError('录音控制消息无效。')
            if not value or len(value) % 2 or len(value) > 65536:
                raise ValueError('录音数据块无效。')
            samples = np.frombuffer(value, dtype='<i2').astype(np.float32) / 32768
            count += samples.size
            text, endpoint = await run_in_threadpool(decode, rec, stream, samples, rate)
            if text != previous:
                await ws.send_json({'partial': text})
                previous = text
            if count >= 20 * rate or (auto and text and endpoint):
                break
        # Flush right context and the last incomplete feature window.
        text, _ = await run_in_threadpool(decode, rec, stream, np.zeros(round(rate * .4), np.float32), rate, True)
        await ws.send_json({'final': text})


@router.websocket('/api/voice/speak')
async def speak(ws: WebSocket):
    async with voice_connection(ws, tts_slots) as accepted:
        if not accepted:
            return
        config = await packet(ws)
        if not isinstance(config, dict) or not isinstance(config.get('voice'), str) or config['voice'] not in SPEAKERS:
            raise ValueError('请选择内置朗读音色。')
        speed = config.get('speed', 1)
        if type(speed) not in (int, float) or not .8 <= speed <= 1.25:
            raise ValueError('语速无效。')
        await ws.send_json({'ready': True})
        while True:
            value = await packet(ws)
            if isinstance(value, dict) and value.get('finish') is True:
                await ws.send_json({'done': True})
                return
            text = value.get('text') if isinstance(value, dict) else None
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 1000:
                raise ValueError('朗读文本长度无效。')
            pcm, rate = await run_in_threadpool(synthesize_pcm, text, config['voice'], speed)
            await ws.send_json({'rate': rate})
            await ws.send_bytes(pcm)
