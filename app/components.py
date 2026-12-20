"""Verified, user-initiated downloads for the Windows runtime and speech models."""
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
from threading import Event, Lock, Thread
import urllib.error
import urllib.request
import zipfile

from fastapi import APIRouter, HTTPException, Request

CATALOG = json.loads((Path(__file__).parent / 'static/component-catalog.json').read_text('utf-8'))
LOCAL = Path(os.getenv('LOCALAPPDATA', Path.home()))
ROOT = Path(os.getenv('CAL_COMPONENT_DIR', LOCAL / 'CognitiveAgentLab/components'))
router = APIRouter(prefix='/api/components')
_lock = Lock()
_jobs = {}
_cancellations = {}


def _install_dirs():
    if not getattr(sys, 'frozen', False):
        return []
    locations = [Path(sys.executable).parent]
    if sys.platform == 'win32':
        import winreg
        key = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\CognitiveAgentLab.Local_is1'
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                old = Path(winreg.QueryValueEx(handle, 'InstallLocation')[0])
                if old.is_absolute() and old not in locations:
                    locations.append(old)
        except OSError:
            pass
    return locations


INSTALL_DIRS = _install_dirs()


def managed_dir(key):
    return ROOT / CATALOG[key]['directory']


def _locations(key):
    yield managed_dir(key)
    if os.getenv('CAL_COMPONENT_DIR'):
        return
    name = CATALOG[key]['directory']
    if key == 'engine':
        for app in INSTALL_DIRS:
            yield app / 'engine'
        if not INSTALL_DIRS:
            yield LOCAL / 'Programs/Ollama'
    else:
        for app in INSTALL_DIRS:
            yield app / ('voices' if key == 'kokoro' else 'models') / name
        yield LOCAL / 'CognitiveAgentLab/models' / name


def vad_dir(folder):
    if (folder / 'silero_vad_v6.onnx').is_file():
        return folder
    for app in INSTALL_DIRS:
        assets = app / '_internal/faster_whisper/assets'
        if (assets / 'silero_vad_v6.onnx').is_file():
            return assets
    if not INSTALL_DIRS:
        from importlib.util import find_spec
        spec = find_spec('faster_whisper')
        if spec and spec.origin:
            return Path(spec.origin).parent / 'assets'
    return folder


def _complete(key, folder):
    if key == 'engine':
        return all((folder / item).is_file() for item in
                   ('ollama.exe', 'lib/ollama/ggml-base.dll', 'lib/ollama/ggml-cpu-x64.dll'))
    for file in CATALOG[key]['files']:
        base = vad_dir(folder) if file['name'] == 'silero_vad_v6.onnx' else folder
        try:
            if (base / file['name']).stat().st_size != file['bytes']:
                return False
        except OSError:
            return False
    return True


def location(key):
    override = {'engine': 'CAL_ENGINE_DIR', 'zipformer': 'CAL_STREAM_ASR_MODEL',
                'whisper': 'CAL_ASR_MODEL'}.get(key)
    if override and os.getenv(override):
        folder = Path(os.environ[override])
        if folder.is_dir():
            return folder
    return next((p for p in _locations(key) if _complete(key, p)), None)


def _set_job(key, **fields):
    with _lock:
        _jobs[key].update(fields)


def _checksum(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _receive(url, path, file, key, done, cancel):
    """Resume a partially transferred file. Reject truncated and mismatched ranges."""
    total = file['bytes']
    start = file.get('offset', 0)
    have = path.stat().st_size if path.exists() else 0
    if have > total:
        path.unlink()
        have = 0
    _set_job(key, completed=done + have)
    if have < total:
        first = start + have
        headers = {'Range': f'bytes={first}-'} if first else {}
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status == 206:
                expected = f'bytes {first}-{start+total-1}/{start+total}'
                if response.headers.get('Content-Range') != expected:
                    raise ValueError('文件分段不匹配，请重试。')
            elif response.status == 200 and not start:
                have = 0
            else:
                raise ValueError('下载源未返回所需分段，请检查网络后重试。')
            with path.open('ab' if have else 'wb') as target:
                while have < total:
                    if cancel.is_set():
                        raise InterruptedError
                    data = response.read(min(512 * 1024, total - have))
                    if not data:
                        raise ConnectionError('连接中断，可继续下载。')
                    target.write(data)
                    have += len(data)
                    _set_job(key, completed=done + have)
    if cancel.is_set():
        raise InterruptedError
    if _checksum(path) != file['sha256']:
        path.unlink()
        raise ValueError('文件校验未通过，请重新下载。')


def _extract_engine(archive, dest, cancel):
    # The verified release's ZIP directory is at the end. The pinned range starts
    # at cuda_v13, omitting CUDA 12. Only read members contained in this range.
    with zipfile.ZipFile(archive) as runtime:
        for item in runtime.infolist():
            if cancel.is_set():
                raise InterruptedError
            name = PurePosixPath(item.filename)
            if item.header_offset < 0 or item.is_dir():
                continue
            if name != PurePosixPath('ollama.exe') and name.parent not in (
                    PurePosixPath('lib/ollama'), PurePosixPath('lib/ollama/cuda_v13')):
                continue
            output = dest / name
            output.parent.mkdir(parents=True, exist_ok=True)
            with runtime.open(item) as src, output.open('wb') as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)


def _download(key, cancel):
    pack = CATALOG[key]
    target = managed_dir(key)
    work = ROOT / ('.' + pack['directory'] + '.partial')
    stage = work / 'ready'
    state = {'state': 'error', 'error': '安装失败，请重试。'}
    try:
        stage.mkdir(parents=True, exist_ok=True)
        done = 0
        for file in pack['files']:
            if cancel.is_set():
                raise InterruptedError
            url = file.get('url', pack['source'] + file['name'])
            path = (work if key == 'engine' else stage) / file['name']
            for attempt in range(3):
                try:
                    _receive(url, path, file, key, done, cancel)
                    break
                except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as exc:
                    if attempt == 2 or (isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 404)):
                        raise
                    if cancel.wait(1 + attempt):
                        raise InterruptedError from exc
            done += file['bytes']
            _set_job(key, completed=done)
        _set_job(key, state='installing')
        if key == 'engine':
            _extract_engine(path, stage, cancel)
        if not _complete(key, stage):
            raise ValueError('组件文件不完整，请重试。')
        if cancel.is_set():
            raise InterruptedError
        # All moves are within the component cache on the same volume.
        if target.exists():
            backup = work / 'previous'
            if backup.exists():
                shutil.rmtree(backup)
            target.rename(backup)
        stage.rename(target)
        shutil.rmtree(work, ignore_errors=True)
        state = {'state': 'installed'}
    except InterruptedError:
        state = {'state': 'paused'}
    except urllib.error.HTTPError as exc:
        state = {'state': 'error', 'error': f'下载源返回 HTTP {exc.code}，请重试。'}
    except (OSError, ValueError, zipfile.BadZipFile, EOFError, http.client.HTTPException) as exc:
        state = {'state': 'error', 'error': str(exc) if isinstance(exc, ValueError) else
                 '下载未完成，请检查网络、磁盘空间和写入权限后重试。'}
    finally:
        with _lock:
            _cancellations.pop(key, None)
            _jobs[key].update(state)


def _status(key):
    pack = CATALOG[key]
    result = {'id':key, 'bytes':sum(f['bytes'] for f in pack['files']), 'completed':0, 'state':'available'}
    with _lock:
        if key in _jobs:
            result.update(_jobs[key])
    if location(key) or (key == 'engine' and os.getenv('OLLAMA_URL')):
        result['state'] = 'installed'
    elif result['state'] == 'installed':
        result['state'] = 'available'
    if result['state'] == 'available':
        partial = ROOT / ('.' + pack['directory'] + '.partial')
        if partial.exists():
            result['state'] = 'paused'
    return result


@router.get('')
def list_components():
    return {'components': [_status(key) for key in CATALOG]}


@router.post('/{key}/{action}')
def change_component(key: str, action: str, request: Request):
    host = request.headers.get('host')
    if request.url.hostname not in ('localhost', '127.0.0.1', '::1') or request.headers.get('origin') != f'http://{host}':
        raise HTTPException(403, '请从本地工作台管理模型。')
    if key not in CATALOG or action not in ('download', 'pause'):
        raise HTTPException(404, '未知组件或操作。')
    with _lock:
        cancel = _cancellations.get(key)
        if action == 'pause':
            if cancel:
                cancel.set()
                _jobs[key]['state'] = 'pausing'
        elif not cancel and not location(key):
            stop = Event()
            _cancellations[key] = stop
            _jobs[key] = {'state':'downloading', 'completed':0}
            Thread(target=_download, args=(key, stop), daemon=True).start()
    return _status(key)
