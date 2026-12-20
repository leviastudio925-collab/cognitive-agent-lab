"""Render local Windows speech for playback through a selected media device."""
import base64
import os
from pathlib import Path
import subprocess
import threading

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app import components
from app.natural_voice import SPEAKERS, prepare_voice, synthesize

router = APIRouter()
slots = threading.BoundedSemaphore(2)
# Only the fixed script goes on the command line. Reply text is UTF-8 stdin.
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
$text = [Console]::In.ReadToEnd()
Add-Type -AssemblyName System.Speech
$synth = [System.Speech.Synthesis.SpeechSynthesizer]::new()
$wave = [IO.MemoryStream]::new()
try {
    $lang = if ($text -match '[\u3400-\u9fff]') { 'zh' } else { 'en' }
    $voice = $synth.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $lang
    } | Select-Object -First 1
    if (!$voice) { exit 3 }
    $synth.SelectVoice($voice.VoiceInfo.Name)
    $synth.SetOutputToWaveStream($wave)
    $synth.Speak($text)
    $synth.SetOutputToNull()
    $wave.Position = 0
    $wave.CopyTo([Console]::OpenStandardOutput())
} finally {
    $synth.Dispose()
    $wave.Dispose()
}
"""
COMMAND = base64.b64encode(SCRIPT.encode('utf-16le')).decode('ascii')


@router.get('/api/voices')
def voices():
    available = components.location('kokoro') is not None
    return {'voices': [{'id': k, 'name': v[1]} for k, v in SPEAKERS.items() if available]
            + [{'id':'system','name':'Windows 系统语音'}]}


@router.post('/api/speech/prepare')
def prepare_speech():
    try:
        prepare_voice()
        return {'ready': True}
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(503, f'本地音色加载失败：{exc}') from exc


class SpeechRequest(BaseModel):
    voice: str = Field(default='system', max_length=32)
    speed: float = Field(default=1.0, ge=0.8, le=1.25)
    text: str = Field(min_length=1, max_length=1000)


@router.post('/api/speech')
def render_speech(req: SpeechRequest):
    if req.voice != 'system':
        if req.voice not in SPEAKERS:
            raise HTTPException(400, '未知的语音预设。')
        if not slots.acquire(blocking=False):
            raise HTTPException(429, '语音合成正忙。')
        try:
            return Response(synthesize(req.text, req.voice, req.speed), media_type='audio/wav',
                            headers={'Cache-Control':'no-store'})
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            raise HTTPException(503, f'离线音色合成失败：{exc}') from exc
        finally:
            slots.release()
    if os.name != 'nt':
        raise HTTPException(501, '自选播放设备需要 Windows 本地语音。')
    if not slots.acquire(blocking=False):
        raise HTTPException(429, '本地语音正在使用，请稍后重试。')
    try:
        exe = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        result = subprocess.run(
            [str(exe), '-NoProfile', '-NonInteractive', '-EncodedCommand', COMMAND],
            input=req.text.encode('utf-8'), capture_output=True, timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode == 3:
            raise HTTPException(503, '请安装与朗读语言匹配的 Windows 桌面语音包。')
        if result.returncode or result.stdout[:4] != b'RIFF':
            raise HTTPException(503, 'Windows 本地语音合成失败。')
        return Response(result.stdout, media_type='audio/wav', headers={'Cache-Control':'no-store'})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(503, 'Windows 本地语音暂时不可用。') from exc
    finally:
        slots.release()
