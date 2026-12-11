"""Windows integration check for lifecycle ownership of the locally shipped CLI."""
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

if sys.platform != 'win32':
    pytest.skip('Windows desktop runtime', allow_module_level=True)

import win32api
import win32event
import win32process
from app.engine import ModelEngine, engine_binary


@pytest.mark.skipif(not engine_binary().is_file(), reason='Windows model runtime is not staged')
def test_single_engine_restarts_and_stops_with_workspace():
    engine = ModelEngine()
    try:
        with ThreadPoolExecutor(max_workers=3) as workers:
            addresses = list(workers.map(lambda _: engine.ready_url(), range(3)))
        assert len(set(addresses)) == 1
        first_pid = win32process.GetProcessId(engine.process)
        win32api.TerminateProcess(engine.process, 1)
        assert win32event.WaitForSingleObject(engine.process, 5000) == win32event.WAIT_OBJECT_0
        engine.ready_url()
        assert first_pid != win32process.GetProcessId(engine.process)
        handle = win32api.OpenProcess(0x00100000, False, win32process.GetProcessId(engine.process))
        try:
            engine.close()
            assert win32event.WaitForSingleObject(handle, 5000) == win32event.WAIT_OBJECT_0
        finally:
            handle.Close()
        with pytest.raises(RuntimeError):
            engine.ready_url()
    finally:
        engine.close()
