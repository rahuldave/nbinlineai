"""Automatic profile selection and explicit tool precedence."""

import asyncio
from types import SimpleNamespace

import pytest
from aidialog.msg_parts import Completion, Msg, ToolUse

from nbinlineai.automatic_tools import select
from nbinlineai.prompt import prepare_context, run_prompt, validate_request


def request(source="Help", **extra):
    body = {"prompt": source, "session_id": "s", "prompt_cell_id": "p",
            "notebook_cells": [{"id": "p", "cell_type": "markdown", "source": source,
                                "metadata": {"nbinlineai": {"role": "prompt"}}}],
            "snapshot_version": 1, "backend": "openai_api", **extra}
    return validate_request(body, preview=True)


class Dispatcher:
    def __init__(self, kernel=None):
        self.kernel = kernel

    async def resolve(self, session_id):
        assert session_id == "s"
        return "k", self.kernel

    async def builtin_available(self, *_args, **_kwargs):
        return False

    async def inspect_preview(self, _kernel_id, _kernel, variables, functions):
        return {name: {"docstring": "Explicit user tool", "parameters": {}}
                for name in [*variables, *functions]}


def test_profile_catalog_and_none_media_rule():
    core, unavailable = select("core", False, server_unavailable=None, kernel_unavailable=None)
    assert set(core) == {"list_cells", "read_cell", "server_folder_info", "server_list_files",
                         "server_search_files", "server_read_file"}
    assert unavailable == []
    agent, _ = select("agent", True, server_unavailable=None, kernel_unavailable=None)
    assert {"replace_cell", "server_replace_file", "server_ensure_directory", "run_python", "run_shell",
            "record_camera", "record_microphone"} <= set(agent)
    assert select("none", True, server_unavailable=None, kernel_unavailable=None) == ({}, [])


def test_explicit_name_overrides_auto_descriptor_and_unavailable(tmp_path):
    body = request("&`server_read_file`", auto_tools="core")
    prepared = asyncio.run(prepare_context(body, Dispatcher(), "k", SimpleNamespace(), preview=True,
                                     server_context={"unavailable": "local files unavailable"}))
    descriptors = prepared[-1]
    assert descriptors["server_read_file"].kind == "kernel"
    assert descriptors["server_read_file"].schema["description"] == "Explicit user tool"
    assert "server_read_file" not in {item["name"] for item in prepared[6]["unavailable_tools"]}
    assert "server_list_files" in {item["name"] for item in prepared[6]["unavailable_tools"]}


def test_agent_omits_missing_kernel_execution_with_reason():
    body = request(auto_tools="agent")
    prepared = asyncio.run(prepare_context(body, Dispatcher(), "k", SimpleNamespace(), preview=True,
                                     server_context={"unavailable": "local files unavailable"}))
    assert "run_python" not in prepared[-1]
    assert "run_shell" in {item["name"] for item in prepared[6]["unavailable_tools"]}


def test_save_hook_reason_removes_only_automatic_file_writes():
    prepared = asyncio.run(prepare_context(request(auto_tools="agent"), Dispatcher(), "k", object(),
        preview=True, server_context={"scope": object(), "manager": SimpleNamespace(pre_save_hook=lambda: None)}))
    assert {"server_list_files", "server_search_files", "server_read_file"} <= set(prepared[-1])
    assert {"server_ensure_directory", "server_create_file", "server_replace_file"}.isdisjoint(prepared[-1])
    unavailable = {item["name"]: item["reason"] for item in prepared[6]["unavailable_tools"]}
    assert all("save hooks" in unavailable[name] for name in (
        "server_ensure_directory", "server_create_file", "server_replace_file"))


def test_legacy_explicit_only_and_separate_reference_limits():
    assert request()["auto_tools"] == "none"
    assert request(auto_tools="core", auto_media=False, server_scope="project")["server_scope"] == "project"
    with pytest.raises(ValueError, match="auto_tools"):
        request(auto_tools="everything")
    with pytest.raises(TypeError, match="auto_media"):
        request(auto_media="true")


def test_entire_model_tool_group_is_preflighted_before_first_effect(monkeypatch):
    from nbinlineai import prompt

    async def complete(*_args, **_kwargs):
        return Completion("test", Msg("assistant", [
            ToolUse(id="first", name="list_cells", arguments={}),
            ToolUse(id="second", name="server_read_file", arguments={}),
        ]))

    monkeypatch.setattr(prompt.providers, "complete", complete)
    bridge = SimpleNamespace(prepare=lambda *_args: pytest.fail("Effect ran before preflight"))

    async def exercise():
        events = []
        kernel = object()
        with pytest.raises(ValueError, match="Invalid tool arguments"):
            async for event in run_prompt(request(auto_tools="core"), Dispatcher(kernel), "k", kernel,
                                          bridge, object(),
                                          server_context={"scope": object()}):
                events.append(event)
        assert [event["type"] for event in events] == ["context"]

    asyncio.run(exercise())


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
def test_session_rebind_during_inspection_prevents_first_model_submission(monkeypatch, backend):
    from nbinlineai import prompt

    kernel = object()

    class RebindingDispatcher(Dispatcher):
        async def inspect(self, _kernel_id, inspected_kernel, _variables, _functions):
            assert inspected_kernel is kernel
            self.kernel = object()
            return {"helper": {"docstring": "A helper", "parameters": {}}}

    async def complete(*_args, **_kwargs):
        pytest.fail("The provider received values from a session that changed kernels")

    monkeypatch.setattr(prompt.providers, "complete", complete)

    async def exercise():
        events = []
        with pytest.raises(ValueError, match="session changed kernels"):
            async for event in run_prompt(request("Use &`helper`", backend=backend),
                                          RebindingDispatcher(kernel), "k", kernel):
                events.append(event)
        assert [event["type"] for event in events] == ["context"]

    asyncio.run(exercise())


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
def test_session_rebind_after_tool_prevents_next_model_round(monkeypatch, backend):
    from nbinlineai import prompt

    kernel = object()
    submissions = []

    class RebindingDispatcher(Dispatcher):
        async def inspect(self, _kernel_id, inspected_kernel, _variables, _functions):
            assert inspected_kernel is kernel
            return {"helper": {"docstring": "A helper", "parameters": {}}}

        async def call(self, _session_id, _kernel_id, called_kernel, _allowed, _name,
                       _arguments, **_kwargs):
            assert called_kernel is kernel
            self.kernel = object()
            return "tool result"

    async def complete(*_args, **_kwargs):
        submissions.append(1)
        return Completion("test", Msg("assistant", [
            ToolUse(id="first", name="helper", arguments={})]))

    monkeypatch.setattr(prompt.providers, "complete", complete)

    async def exercise():
        events = []
        with pytest.raises(ValueError, match="session changed kernels"):
            async for event in run_prompt(request("Use &`helper`", backend=backend),
                                          RebindingDispatcher(kernel), "k", kernel):
                events.append(event)
        assert [event["type"] for event in events] == [
            "context", "tool_start", "tool_result", "context"]
        assert len(submissions) == 1

    asyncio.run(exercise())


@pytest.mark.parametrize("later_name,later_args,reason", [
    ("server_replace_file", {"path": "x.txt", "content": "new", "expected_sha256": "bad"}, "SHA-256"),
    ("server_search_files", {"query": "", "path": ""}, "query"),
    ("server_create_file", {"path": "OTHER.IPYNB", "content": "{}"}, "Notebook files"),
    ("run_shell", {"command": "echo okay", "timeout": 999}, "timeout"),
])
def test_static_invalid_later_call_prevents_earlier_file_create(
    monkeypatch, later_name, later_args, reason,
):
    from nbinlineai import prompt

    class Available(Dispatcher):
        async def builtin_available(self, *_args, **_kwargs):
            return True

    async def complete(*_args, **_kwargs):
        return Completion("test", Msg("assistant", [
            ToolUse(id="first", name="server_create_file", arguments={"path": "first.txt", "content": "first"}),
            ToolUse(id="second", name=later_name, arguments=later_args),
        ]))

    monkeypatch.setattr(prompt.providers, "complete", complete)

    async def no_effect(*_args, **_kwargs):
        pytest.fail("File create ran before later call validation")

    monkeypatch.setattr(prompt, "dispatch_server_file", no_effect)

    async def exercise():
        kernel = object()
        with pytest.raises(ValueError, match=reason):
            async for _ in run_prompt(request(auto_tools="agent"), Available(kernel), "k", kernel,
                                      server_context={"scope": object()}):
                pass

    asyncio.run(exercise())
