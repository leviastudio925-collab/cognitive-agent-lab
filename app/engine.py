"""Own a private, loopback-only Ollama process tree for one Windows session."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import uuid
import urllib.request

import pywintypes
import win32api
import win32job
import win32process
import win32event


def engine_binary():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / 'engine' / 'ollama.exe'
    return Path(os.getenv('CAL_ENGINE_DIR', Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Ollama')) / 'ollama.exe'


class ModelEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.job = None
        self.process = None
        self.url = None
        self.closed = False

    def _release(self):
        # Closing the job also stops any model runner and frees its GPU memory.
        if self.job is not None:
            self.job.Close()
            self.job = None
        if self.process is not None:
            win32event.WaitForSingleObject(self.process, 3000)
            self.process.Close()
            self.process = None
        self.url = None

    def close(self):
        with self.lock:
            self.closed = True
            self._release()

    def ready_url(self):
        with self.lock:
            if self.closed:
                raise RuntimeError('工作台正在退出。')
            if self.process is not None and win32event.WaitForSingleObject(self.process, 0) == win32event.WAIT_TIMEOUT:
                return self.url
            self._release()
            try:
                return self._start()
            except pywintypes.error as exc:
                self._release()
                raise RuntimeError(f'Windows 无法启动推理引擎：{exc}') from exc
            except Exception:
                self._release()
                raise

    def _start(self):
        exe = engine_binary()
        if not exe.is_file():
            raise RuntimeError('找不到内置推理引擎，请重新运行安装程序。')
        with socket.socket() as available:
            available.bind(('127.0.0.1', 0))
            port = available.getsockname()[1]
        address = f'127.0.0.1:{port}'
        env = dict(os.environ, OLLAMA_HOST=address, OLLAMA_NO_CLOUD='1',
                   OLLAMA_MAX_LOADED_MODELS='1', OLLAMA_NOPRUNE='1')
        self.job = win32job.CreateJobObject(None, 'CognitiveAgentLab-' + uuid.uuid4().hex)
        kind = win32job.JobObjectExtendedLimitInformation
        limits = win32job.QueryInformationJobObject(self.job, kind)
        limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(self.job, kind, limits)
        params = subprocess.list2cmdline([str(exe), 'serve'])
        flags = subprocess.CREATE_NO_WINDOW | win32process.CREATE_SUSPENDED
        self.process, thread, _, _ = win32process.CreateProcess(
            str(exe), params, None, None, False, flags, env, str(exe.parent), win32process.STARTUPINFO())
        try:
            win32job.AssignProcessToJobObject(self.job, self.process)
            win32process.ResumeThread(thread)
        except Exception:
            win32api.TerminateProcess(self.process, 1)
            raise
        finally:
            thread.Close()
        url = 'http://' + address
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            if win32event.WaitForSingleObject(self.process, 0) != win32event.WAIT_TIMEOUT:
                raise RuntimeError('本地推理引擎未能启动，请刷新模型列表重试。')
            try:
                with client.open(url + '/api/version', timeout=0.6) as response:
                    if json.load(response).get('version'):
                        self.url = url
                        return url
            except (OSError, ValueError):
                time.sleep(0.15)
        raise RuntimeError('本地推理引擎启动超时，请刷新模型列表重试。')
