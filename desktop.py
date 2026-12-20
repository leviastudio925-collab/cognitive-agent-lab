"""Run the local API, model engine and desktop workspace as one application."""
import os
from pathlib import Path
import socket
import sys
import threading
import time

import uvicorn


def main():
    if getattr(sys, 'frozen', False):
        os.environ.setdefault('CAL_DATA_DIR', str(Path(os.environ['LOCALAPPDATA']) / 'CognitiveAgentLab'))
    from app.main import DATA, app
    engine = None
    if sys.platform == 'win32' and not os.getenv('OLLAMA_URL'):
        from app.engine import ModelEngine
        engine = ModelEngine()
        app.state.engine = engine
    server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False,
                                           ws='wsproto', loop='asyncio', http='h11'))
    worker = None
    with socket.socket() as listener:
        try:
            listener.bind(('127.0.0.1', 8765))
            listener.listen()
            if '--serve' in sys.argv:
                server.run(sockets=[listener])
                return
            import webview
            worker = threading.Thread(target=server.run, kwargs={'sockets':[listener]}, daemon=True)
            worker.start()
            deadline = time.monotonic() + 10
            while not server.started:
                if not worker.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError('本地工作台启动失败。')
                time.sleep(0.05)
            webview.settings['ALLOW_DOWNLOADS'] = True
            window = webview.create_window('Cognitive Agent Lab', 'http://127.0.0.1:8765',
                                  width=1360, height=850, min_size=(760, 560),
                                  background_color='#ffffff', text_select=True)
            if sys.platform == 'win32':
                from app.device_access import configure_device_access
                configure_device_access(window)
            webview.start(gui='edgechromium' if sys.platform == 'win32' else None,
                          private_mode=False, storage_path=str(DATA / 'webview'))
        finally:
            server.should_exit = True
            if engine:
                engine.close()
            if worker:
                worker.join(3)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        if sys.platform != 'win32' or '--serve' in sys.argv:
            raise
        import ctypes
        message = '工作台已打开，或本地端口 8765 已被占用。' if getattr(error, 'winerror', None) == 10048 else str(error)
        ctypes.windll.user32.MessageBoxW(None, message, 'Cognitive Agent Lab', 16)
