"""Preview inspection waits for the server kernel manager's separate status stream."""

import asyncio
import json

import pytest
from traitlets import HasTraits, Unicode

from nbinlineai.kernel import MARKER, KernelDispatcher


def _message(kind, parent="own", **content):
    return {"msg_type": kind, "parent_header": {"msg_id": parent}, "content": content}


class _Client:
    def __init__(self):
        self.iopub = asyncio.Queue()
        self.stopped = False

    def start_channels(self):
        pass

    def stop_channels(self):
        self.stopped = True

    def execute(self, *_args, **_kwargs):
        self.iopub.put_nowait(_message("status", execution_state="busy"))
        self.iopub.put_nowait(_message("stream", text=MARKER + json.dumps({"bump": {"docstring": "ok"}})))
        self.iopub.put_nowait(_message("status", execution_state="idle"))
        return "own"

    async def get_iopub_msg(self, timeout):
        if timeout == 0:
            return self.iopub.get_nowait()
        return await asyncio.wait_for(self.iopub.get(), timeout)

    async def get_shell_msg(self, timeout):
        return _message("execute_reply", status="ok")


class _Kernel(HasTraits):
    execution_state = Unicode("idle")

    def __init__(self):
        super().__init__()
        self.test_client = _Client()
        self.observers = 0

    def client(self):
        return self.test_client

    def observe(self, handler, names="execution_state", type="change"):
        self.observers += 1
        return super().observe(handler, names=names, type=type)

    def unobserve(self, handler, names="execution_state", type="change"):
        self.observers -= 1
        return super().unobserve(handler, names=names, type=type)

    async def interrupt_kernel(self):
        raise AssertionError("A completed inspection must not interrupt the kernel")


@pytest.mark.parametrize("outcome", ["delayed_idle", "foreign_execution", "foreign_already_settled",
                                     "no_idle", "cancelled"])
def test_preview_inspection_status_synchronization(outcome):
    async def run():
        kernel = _Kernel()
        dispatcher = KernelDispatcher(None, None)
        loop = asyncio.get_running_loop()
        if outcome not in ("no_idle", "foreign_already_settled"):
            loop.call_later(0.01, setattr, kernel, "execution_state", "busy")
            loop.call_later(0.08, setattr, kernel, "execution_state", "idle")
        if outcome == "foreign_execution":
            loop.call_later(0.03, kernel.test_client.iopub.put_nowait,
                            _message("status", parent="other", execution_state="busy"))
        if outcome == "foreign_already_settled":
            async def shell_with_foreign_execution(timeout):
                kernel.execution_state = "busy"
                kernel.execution_state = "idle"
                kernel.test_client.iopub.put_nowait(
                    _message("status", parent="other", execution_state="busy"))
                return _message("execute_reply", status="ok")

            kernel.test_client.get_shell_msg = shell_with_foreign_execution
        task = asyncio.create_task(dispatcher.inspect_preview("kernel-1", kernel, [], ["bump"]))
        try:
            if outcome == "delayed_idle":
                await asyncio.sleep(0.04)
                assert not task.done(), "Dispatcher returned before the manager observed idle"
                assert await task == {"bump": {"docstring": "ok"}}
            elif outcome == "cancelled":
                await asyncio.sleep(0.04)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                with pytest.raises(ValueError, match="Kernel is busy"):
                    await task
        finally:
            assert kernel.observers == 0
            assert kernel.test_client.stopped

    asyncio.run(run())


def test_discovery_batches_names_and_bounds_aggregate_result(monkeypatch):
    async def run():
        dispatcher = KernelDispatcher(None, None)
        batches = []

        async def fake_execute(_kernel_id, _kernel, _operation, payload, **kwargs):
            batches.append((payload["names"], kwargs["timeout"]))
            return {name: {"docstring": "small", "parameters": {}} for name in payload["names"]}

        monkeypatch.setattr(dispatcher, "execute", fake_execute)
        names = [f"tool_{index}" for index in range(45)]
        found = await dispatcher.inspect("k", object(), [], names)
        assert list(found) == names
        assert [len(batch) for batch, _ in batches] == [20, 20, 5]
        assert all(0 < timeout <= 5 for _, timeout in batches)

        async def oversized(_kernel_id, _kernel, _operation, payload, **_kwargs):
            return {name: {"docstring": "x" * 7000} for name in payload["names"]}

        monkeypatch.setattr(dispatcher, "execute", oversized)
        with pytest.raises(ValueError, match="descriptions are too large"):
            await dispatcher.inspect("k", object(), [], names)

    asyncio.run(run())


def test_builtin_capability_busy_is_retry_error_not_missing_package(monkeypatch):
    async def run():
        dispatcher = KernelDispatcher(None, None)

        async def busy(*_args, **_kwargs):
            raise ValueError("Kernel is busy; refresh the context preview when it is idle")

        monkeypatch.setattr(dispatcher, "execute", busy)
        with pytest.raises(ValueError, match="Kernel is busy"):
            await dispatcher.builtin_available("k", object(), ["run_shell"], preview=True)

        async def missing(*_args, **_kwargs):
            return {"available": False}

        monkeypatch.setattr(dispatcher, "execute", missing)
        assert await dispatcher.builtin_available("k", object(), ["run_shell"], preview=True) is False

    asyncio.run(run())


def test_kernel_rebinding_while_waiting_for_dispatch_lock_prevents_call(monkeypatch):
    async def run():
        dispatcher = KernelDispatcher(None, None)
        original = object()
        replacement = object()
        bound = original
        client_called = False

        async def resolve(_session_id):
            return "k", bound

        monkeypatch.setattr(dispatcher, "resolve", resolve)
        lock = asyncio.Lock()
        await lock.acquire()
        dispatcher._locks["k"] = lock
        task = asyncio.create_task(dispatcher.call_builtin("s", "k", original, "run_shell",
                                                           {"command": "echo forbidden"}))
        await asyncio.sleep(0)
        bound = replacement
        lock.release()
        with pytest.raises(ValueError, match="changed kernels"):
            await task
        assert client_called is False

    asyncio.run(run())


def test_more_than_twenty_tools_in_real_isolated_kernel(tmp_path):
    from jupyter_client import AsyncKernelManager

    async def run():
        manager = AsyncKernelManager(kernel_name="python3")
        await manager.start_kernel(cwd=str(tmp_path))
        try:
            client = manager.client()
            client.start_channels()
            try:
                await client.wait_for_ready(timeout=10)
                source = "\n".join(f"def tool_{index}(value: int = {index}): return value"
                                   for index in range(25))
                msg_id = client.execute(source, silent=True, store_history=False)
                while True:
                    reply = await client.get_shell_msg(timeout=10)
                    if reply.get("parent_header", {}).get("msg_id") == msg_id:
                        assert reply["content"]["status"] == "ok"
                        break
            finally:
                client.stop_channels()
            names = [f"tool_{index}" for index in range(25)]
            result = await KernelDispatcher(None, None).inspect("isolated", manager, [], names)
            assert list(result) == names
            assert all(result[name]["identity"] for name in names)
        finally:
            await manager.shutdown_kernel(now=True)

    asyncio.run(run())


def test_slow_discovery_uses_same_aggregate_deadline_for_preview_and_run(monkeypatch):
    from nbinlineai import kernel as kernel_module

    async def run():
        dispatcher = KernelDispatcher(None, None)

        async def slow_execute(*_args, **_kwargs):
            await asyncio.sleep(0.1)
            return {}

        monkeypatch.setattr(dispatcher, "execute", slow_execute)
        monkeypatch.setattr(kernel_module, "DISCOVERY_DEADLINE", 0.01)
        with pytest.raises(ValueError, match="discovery timed out"):
            await dispatcher.inspect("k", object(), [], ["slow"])
        with pytest.raises(ValueError, match="discovery timed out"):
            await dispatcher.inspect_preview("k", object(), [], ["slow"])

    asyncio.run(run())
