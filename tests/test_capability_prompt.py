"""The model sees the effective, budgeted tool grants for this question."""

import asyncio

import pytest
from aidialog.msg_parts import Completion, Msg, Text

from nbinlineai.prompt import prepare_context, preview_context, run_prompt, validate_request


def request(source="Help", **extra):
    return validate_request(
        {
            "prompt": source,
            "session_id": "s",
            "prompt_cell_id": "p",
            "notebook_cells": [
                {
                    "id": "p",
                    "cell_type": "markdown",
                    "source": source,
                    "metadata": {"nbinlineai": {"role": "prompt"}},
                }
            ],
            "snapshot_version": 1,
            "backend": "openai_api",
            **extra,
        },
        preview=True,
    )


class Dispatcher:
    async def builtin_available(self, *_args, **_kwargs):
        return True

    async def inspect_preview(self, _kernel_id, _kernel, variables, functions):
        return {
            name: {"docstring": "User function", "parameters": {}}
            for name in [*variables, *functions]
        }


@pytest.mark.parametrize(
    "profile,media,expected",
    [
        ("core", False, ("Read-only", "server_read_file", "list_cells")),
        ("agent", False, ("server_create_file", "run_shell", "kernel")),
        ("none", False, ("Automatic tools are disabled",)),
        ("core", True, ("record_camera", "save_to='auto'", "assets")),
    ],
)
def test_effective_capability_prompt(profile, media, expected):
    prepared = asyncio.run(
        prepare_context(
            request(auto_tools=profile, auto_media=media),
            Dispatcher(),
            "k",
            object(),
            preview=True,
            server_context={"scope": object()},
        )
    )
    prefix = prepared[3]
    assert all(fragment in prefix for fragment in expected)
    assert "Originating notebook folder" not in prefix


def test_explicit_custom_and_write_replacement_not_called_read_only():
    prepared = asyncio.run(
        prepare_context(
            request("Use &`server_read_file` and &`custom_writer`", auto_tools="core"),
            Dispatcher(),
            "k",
            object(),
            preview=True,
            server_context={"unavailable": "server unavailable"},
        )
    )
    prefix = prepared[3]
    assert "custom_writer" in prefix
    assert "server_read_file" in prefix
    assert "may have side effects" in prefix
    assert "Read-only inspection of server files" not in prefix
    assert "server_list_files" not in prepared[-1]


def test_explicit_browser_write_and_none_profile_keep_their_grants():
    class ExplicitDispatcher(Dispatcher):
        async def inspect_preview(self, kernel_id, kernel, variables, functions):
            info = await super().inspect_preview(kernel_id, kernel, variables, functions)
            info["write_cell"]["frontend_special"] = "insert_code"
            return info

    prepared = asyncio.run(
        prepare_context(
            request("Use &`write_cell` and &`custom_writer`", auto_tools="none"),
            ExplicitDispatcher(),
            "k",
            object(),
            preview=True,
        )
    )
    prefix = prepared[3]
    assert "Automatic tools are disabled" in prefix
    assert "write_cell" in prefix
    assert "may change the document" in prefix
    assert "custom_writer" in prefix
    assert "may have side effects" in prefix
    assert "No tools are offered" not in prefix


@pytest.mark.parametrize(
    "scope,phrase",
    [
        ("notebook", "originating notebook folder"),
        ("project", "authorized server root"),
    ],
)
def test_server_scope_is_described_without_an_absolute_path(scope, phrase):
    prepared = asyncio.run(
        prepare_context(
            request(auto_tools="agent", server_scope=scope),
            Dispatcher(),
            "k",
            object(),
            preview=True,
            server_context={"scope": object()},
        )
    )
    assert phrase in prepared[3]
    assert "/Users/" not in prepared[3]
    assert "does not sandbox kernel subprocesses" in prepared[3]


def test_response_style_remains_separate_from_capabilities():
    prepared = asyncio.run(
        prepare_context(
            request(auto_tools="agent", prompt_mode="learning"),
            Dispatcher(),
            "k",
            object(),
            preview=True,
            server_context={"scope": object()},
        )
    )
    assert "at most 3 lines" in prepared[4]
    assert "Effective tools" not in prepared[4]
    assert "at most 3 lines" not in prepared[3]


def test_unavailable_tools_are_not_promised():
    prepared = asyncio.run(
        prepare_context(
            request(auto_tools="agent"),
            Dispatcher(),
            "k",
            object(),
            preview=True,
            server_context={"unavailable": "server unavailable"},
        )
    )
    prefix = prepared[3]
    assert "Read-only inspection of server files" not in prefix
    assert "Server file or folder writes" not in prefix
    assert "server_read_file" not in prepared[-1]
    assert "server_create_file" not in prepared[-1]
    assert "run_python" in prefix
    assert "not offered" in prefix


def test_preview_and_execution_use_same_budgeted_capability_text(monkeypatch):
    from nbinlineai import prompt

    captured = []
    built_system = []
    original_build = prompt.build_context

    def build(*args, **kwargs):
        result = original_build(*args, **kwargs)
        built_system.append(result.messages[0].text)
        return result

    async def complete(_backend, _model, messages, _tools, **_options):
        captured.append(messages[0].text)
        return Completion("test", Msg("assistant", [Text("Done")]))

    monkeypatch.setattr(prompt.providers, "complete", complete)
    monkeypatch.setattr(prompt, "build_context", build)
    body = request(auto_tools="core")
    dispatcher = Dispatcher()
    kernel = object()

    async def exercise():
        preview = await preview_context(
            body, dispatcher, "k", kernel, server_context={"scope": object()}
        )
        assert preview["tools"]
        dispatcher.resolve = lambda *_args: asyncio.sleep(0, result=("k", kernel))
        events = [
            event
            async for event in run_prompt(
                body, dispatcher, "k", kernel, server_context={"scope": object()}
            )
        ]
        assert events[0]["type"] == "context"
        assert events[-1]["type"] == "done"

    asyncio.run(exercise())
    assert built_system == [captured[0], captured[0]]
    assert "server_read_file" in captured[0]


def test_capability_block_is_fixed_budget_material(monkeypatch):
    from nbinlineai import context_budget
    from nbinlineai.context_budget import ContextWindowExceededError

    body = request(auto_tools="core")

    async def exercise():
        preview = await preview_context(
            body, Dispatcher(), "k", object(), server_context={"scope": object()}
        )
        monkeypatch.setattr(context_budget, "MAX_CONTEXT_CHARS", preview["context_chars"] - 1)
        with pytest.raises(ContextWindowExceededError, match="Shorten the prompt"):
            await preview_context(
                body, Dispatcher(), "k", object(), server_context={"scope": object()}
            )

    asyncio.run(exercise())
