"""Provider loop and real IPython kernel bridge regressions."""

import asyncio

import pytest
from aidialog.msg_parts import Completion, Msg, Refusal, Text, Thinking, ToolUse
from jupyter_client import AsyncKernelManager

from nbinlineai import providers
from nbinlineai.config import DEFAULT_MODELS, MODEL_CAPABILITIES, MODEL_CHOICES
from nbinlineai.context_budget import MAX_CONTEXT_CHARS, build_context, eligible_units
from nbinlineai.kernel import KernelDispatcher
from nbinlineai.prompt import (
    COMMON_RESPONSE_INSTRUCTIONS,
    PROMPT_MODE_INSTRUCTIONS,
    run_prompt,
    validate_request,
)
from nbinlineai.tool_schema import fastllm_tool


@pytest.fixture(autouse=True)
def isolated_key_store(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


def _body(prompt="What is $`x`? Use &`add`."):
    return {
        "prompt": prompt,
        "session_id": "session-1",
        "prompt_cell_id": "prompt-2",
        "preceding_cells": [{"id": "code-1", "cell_type": "code", "source": "x = 7"}],
        "backend": "openai_api",
        "model": "test-model",
        "max_tool_steps": 3,
    }


async def _execute_user_code(kernel, code):
    client = kernel.client()
    client.start_channels()
    try:
        await client.wait_for_ready(timeout=15)
        msg_id = client.execute(code)
        while True:
            msg = await client.get_iopub_msg(timeout=10)
            if msg.get("parent_header", {}).get("msg_id") != msg_id:
                continue
            if msg.get("msg_type") == "status" and msg["content"].get("execution_state") == "idle":
                return
    finally:
        client.stop_channels()


class _Sessions:
    def __init__(self, kernel):
        self.kernel = kernel

    async def get_session(self, *, session_id):
        if session_id != "session-1":
            from tornado.web import HTTPError
            raise HTTPError(404)
        return {"type": "notebook", "kernel": {"id": "kernel-1", "name": "python3"}}


class _Kernels:
    def __init__(self, kernel):
        self.kernel = kernel

    def __contains__(self, kernel_id):
        return kernel_id == "kernel-1"

    def get_kernel(self, kernel_id):
        return self.kernel


def test_live_kernel_introspection_dispatch_and_provider_loop(monkeypatch):
    async def run():
        kernel = AsyncKernelManager(kernel_name="python3")
        await kernel.start_kernel()
        try:
            await _execute_user_code(kernel, "x = 7\ndef add(n: int, delta: int = 2):\n    return n + delta\ndef collect(values: list[int]):\n    return sum(values)\ndef bad(*args):\n    return args\nasync def async_tool():\n    return 1")
            dispatcher = KernelDispatcher(_Sessions(kernel), _Kernels(kernel))
            kernel_id, bound_kernel = await dispatcher.resolve("session-1")
            info = await dispatcher.inspect(kernel_id, bound_kernel, ["x"], ["add"])
            assert info["x"]["repr"] == "7"
            assert info["add"]["parameters"]["delta"]["default"] == "2"
            generic = await dispatcher.inspect(kernel_id, bound_kernel, [], ["collect"])
            assert fastllm_tool("collect", generic["collect"])["parameters"]["properties"]["values"]["items"] == {"type": "integer"}
            assert await dispatcher.call("session-1", kernel_id, bound_kernel, {"add"}, "add", {"n": 5}) == "7"
            with pytest.raises(ValueError, match="not registered"):
                await dispatcher.call("session-1", kernel_id, bound_kernel, {"add"}, "other", {})
            with pytest.raises(ValueError, match="invalid JSON"):
                await dispatcher.call("session-1", kernel_id, bound_kernel, {"add"}, "add", "{")
            with pytest.raises(ValueError, match="argument name"):
                await dispatcher.call("session-1", kernel_id, bound_kernel, {"add"}, "add", {"x.y": 1})
            with pytest.raises(ValueError, match="Async tool functions"):
                await dispatcher.call("session-1", kernel_id, bound_kernel, {"async_tool"}, "async_tool", {})
            await _execute_user_code(kernel, "helper_count = len([name for name in get_ipython().user_ns if name.startswith('_nbinlineai_bridge_')])")
            assert (await dispatcher.inspect(kernel_id, bound_kernel, ["helper_count"], []))["helper_count"]["repr"] == "0"

            calls = []

            async def fake_complete(backend, model, messages, tools):
                calls.append((backend, model, messages, tools))
                if len(calls) == 1:
                    return Completion(model, Msg("assistant", [ToolUse(id="c1", name="add", arguments={"n": 5})]))
                assert messages[-1].role == "tool"
                assert messages[-1].content[0].text == "7"
                return Completion(model, Msg("assistant", [Text("The answer is 7.")]))

            monkeypatch.setattr(providers, "complete", fake_complete)
            events = [event async for event in run_prompt(_body(), dispatcher, kernel_id, bound_kernel)]
            assert [event["type"] for event in events] == ["context", "tool_start", "tool_result", "context", "text_delta", "done"]
            assert events[0]["variables"]["x"]["repr"] == "7"
            assert events[2]["text"] == "7"
            assert "x = 7" in calls[0][2][0].text
            assert "7" in calls[0][2][1].text
            with pytest.raises(ValueError, match="Unsupported function signature"):
                async for _ in run_prompt(_body("Use &`bad`"), dispatcher, kernel_id, bound_kernel):
                    pass
        finally:
            await kernel.shutdown_kernel(now=True)

    asyncio.run(run())


def test_history_only_complete_pairs():
    cells = [
        {"id": "p1", "cell_type": "markdown", "source": "question", "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "o1", "cell_type": "markdown", "source": "answer", "metadata": {"nbinlineai": {"isOutputCell": True, "promptCellId": "p1", "status": "done"}}},
        {"id": "p2", "cell_type": "markdown", "source": "pending", "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "o2", "cell_type": "markdown", "source": "partial", "metadata": {"nbinlineai": {"isOutputCell": True, "promptCellId": "p2", "status": "running"}}},
    ]
    built = build_context(cells, eligible_units(cells), [], "", "", "next", [])
    assert [(m.role, m.text) for m in built.messages[1:3]] == [
        ("user", "question"), ("assistant", "answer")]
    assert built.counts["cell_count"] == 2


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
def test_mixed_notebook_source_is_ordered_without_ai_history_duplication(monkeypatch, backend):
    cells = [
        {"id": "md-1", "cell_type": "markdown", "source": "# Study notes"},
        {"id": "code-1", "cell_type": "code", "source": "x = 7", "execution_count": 3},
        {"id": "prompt-1", "cell_type": "markdown", "source": "Earlier AI question", "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "answer-1", "cell_type": "markdown", "source": "Earlier AI answer", "metadata": {"nbinlineai": {"isOutputCell": True, "promptCellId": "prompt-1", "status": "done"}}},
        {"id": "prompt-2", "cell_type": "markdown", "source": "Pending AI question", "metadata": {"nbinlineai": {"is_prompt_cell": True}}},
        {"id": "answer-2", "cell_type": "markdown", "source": "Failed AI answer", "metadata": {"nbinlineai": {"role": "response", "prompt_cell_id": "prompt-2", "status": "error"}}},
        {"id": "orphan", "cell_type": "markdown", "source": "Orphan AI answer", "metadata": {"nbinlineai": {"is_output_cell": True, "prompt_cell_id": "missing"}}},
        {"id": "raw-1", "cell_type": "raw", "source": "RAW CELL"},
        {"id": "md-2", "cell_type": "markdown", "source": "Interpret x as seven."},
    ]
    captured = {}

    async def fake_complete(selected_backend, model, messages, tools):
        captured.update(backend=selected_backend, messages=messages)
        return Completion(model, Msg("assistant", [Text("OK")]))

    monkeypatch.setattr(providers, "complete", fake_complete)

    async def run():
        return [event async for event in run_prompt({**_body("Summarize"), "backend": backend, "preceding_cells": cells}, None, "kernel-1", None)]

    events = asyncio.run(run())
    assert captured["backend"] == backend
    system = captured["messages"][0].text
    assert system.index("# Study notes") < system.index("x = 7") < system.index("Interpret x as seven.")
    assert "Markdown cell md-1" in system and "Code cell code-1" in system
    assert "execution count 3" in system
    for omitted in ("Earlier AI question", "Earlier AI answer", "Pending AI question", "Failed AI answer", "Orphan AI answer", "RAW CELL"):
        assert omitted not in system
    assert [(message.role, message.text) for message in captured["messages"][1:]] == [
        ("user", "Earlier AI question"), ("assistant", "Earlier AI answer"), ("user", "Summarize")
    ]
    context = events[0]
    assert context["code_cells"] == 1 and context["markdown_cells"] == 2
    assert context["code_chars"] == len("x = 7")
    assert context["markdown_chars"] == len("# Study notes") + len("Interpret x as seven.")
    assert context["source_chars"] == context["code_chars"] + context["markdown_chars"]


def test_combined_source_limit_and_malformed_metadata():
    cells = [
        {"id": "m", "cell_type": "markdown", "source": "m" * 35000, "metadata": "broken"},
        {"id": "c", "cell_type": "code", "source": "c" * 35000, "metadata": {"nbinlineai": "broken"}},
        {"id": "after", "cell_type": "markdown", "source": "NEAREST_SOURCE"},
    ]
    built = build_context(cells, eligible_units(cells), [], "", "", "next", [])
    counts = built.counts
    assert counts["code_cells"] == 1 and counts["markdown_cells"] == 2
    assert counts["partial_cell_count"] == 1 and counts["source_truncated"] is True
    assert counts["context_chars"] <= MAX_CONTEXT_CHARS
    source = built.messages[0].text
    assert source.index("Markdown cell m") < source.index("Code cell c") < source.index("NEAREST_SOURCE")
    assert source.endswith("NEAREST_SOURCE")


def test_request_rejects_bad_backend_and_args(monkeypatch):
    monkeypatch.setattr("nbinlineai.config.load_server_env", lambda: None)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    assert validate_request({**_body(), "backend": "openai_codex_subscription"})["backend"] == (
        "openai_codex_subscription"
    )
    with pytest.raises(ValueError, match="max_tool_steps"):
        validate_request({**_body(), "max_tool_steps": 100})
    with pytest.raises(ValueError, match="Invalid model"):
        validate_request({**_body(), "model": "../bad"})


def test_prompt_mode_request_default_and_invalid_values(monkeypatch):
    monkeypatch.setattr("nbinlineai.prompt.provider_status", lambda: {"openai_api": {"configured": True}})
    assert validate_request(_body("Hello"))["prompt_mode"] == "compact"
    for invalid in (None, "FULL", "brief", 1, ["learning"]):
        with pytest.raises(ValueError, match="prompt_mode must be one of: compact, full, learning"):
            validate_request({**_body("Hello"), "prompt_mode": invalid})


def test_custom_instructions_and_effort_validation(monkeypatch):
    monkeypatch.setattr("nbinlineai.prompt.provider_status", lambda: {
        "openai_api": {"configured": True}, "anthropic_api": {"configured": True}
    })
    base = {**_body("Hello"), "model": "gpt-6-sol"}
    assert validate_request(base.copy())["reasoning_effort"] is None
    assert validate_request({**base, "reasoning_effort": "default"})["reasoning_effort"] is None
    assert validate_request({**base, "reasoning_effort": "max", "prompt_instructions": "Explain carefully"})[
        "reasoning_effort"] == "max"
    for invalid in (None, "", " \n ", 2, "x" * 8001):
        with pytest.raises(ValueError, match="prompt_instructions must be nonempty"):
            validate_request({**base, "prompt_instructions": invalid})
    for request in (
        {**base, "reasoning_effort": "minimal"},
        {**base, "model": "gpt-6-astra", "reasoning_effort": "none"},
        {**base, "model": "custom-model", "reasoning_effort": "low"},
        {**base, "backend": "anthropic_api", "model": "claude-haiku-4-5-20251001", "reasoning_effort": "high"},
    ):
        with pytest.raises(ValueError, match="reasoning_effort"):
            validate_request(request)
    assert validate_request({**base, "model": "custom-model", "reasoning_effort": "default"})[
        "reasoning_effort"] is None


def test_common_instructions_validation(monkeypatch):
    monkeypatch.setattr("nbinlineai.prompt.provider_status", lambda: {"openai_api": {"configured": True}})
    base = _body("Hello")
    for value in ("", "Use $x$ inline.", "x" * 8000):
        assert validate_request({**base, "common_instructions": value})["common_instructions"] == value
    for value in (None, 42, [], "x" * 8001):
        with pytest.raises(ValueError, match="common_instructions must be text of at most 8000"):
            validate_request({**base, "common_instructions": value})


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
@pytest.mark.parametrize("mode", ["compact", "full", "learning"])
@pytest.mark.parametrize("common", [None, "Custom shared text", ""])
def test_common_instructions_precede_each_style(monkeypatch, backend, mode, common):
    captured = []

    async def fake_complete(selected, model, messages, tools):
        captured.append(messages[0].text)
        return Completion(model, Msg("assistant", [Text("OK")]))

    monkeypatch.setattr(providers, "complete", fake_complete)
    request = {**_body("Explain"), "backend": backend, "prompt_mode": mode}
    if common is not None:
        request["common_instructions"] = common
    if mode == "full":
        request["prompt_instructions"] = "Custom full style"
    asyncio.run(_collect_common(run_prompt(request, None, "kernel", None)))
    system = captured[0]
    expected = COMMON_RESPONSE_INSTRUCTIONS if common is None else common
    assert system.count("Common response instructions:") == (1 if expected else 0)
    if expected:
        assert system.count(expected) == 1
    assert system.index("Common response instructions:") < system.index("Response style for this run") if expected else "Common response instructions:" not in system
    assert system.endswith("Custom full style" if mode == "full" else PROMPT_MODE_INSTRUCTIONS[mode])


async def _collect_common(stream):
    return [event async for event in stream]


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
def test_custom_style_reaches_provider_with_history_and_tool_roundtrip(monkeypatch, backend):
    captured = []

    async def fake_complete(selected_backend, model, messages, tools, *, reasoning_effort):
        captured.append((selected_backend, messages[:], tools, reasoning_effort))
        if len(captured) == 1:
            return Completion(model, Msg("assistant", [ToolUse(id="call-1", name="add", arguments={"n": 1})]))
        return Completion(model, Msg("assistant", [Text("Answer")]))

    class Dispatcher:
        def __init__(self, kernel):
            self.kernel = kernel

        async def resolve(self, session_id):
            assert session_id == "session-1"
            return "kernel-1", self.kernel

        async def inspect(self, *_args):
            return {"add": {"parameters": {"n": {"type": "int"}}}}

        async def call(self, *_args):
            return "2"

    monkeypatch.setattr(providers, "complete", fake_complete)
    cells = [
        {"id": "md", "cell_type": "markdown", "source": "# Notebook context"},
        {"id": "old-p", "cell_type": "markdown", "source": "Earlier question", "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "old-a", "cell_type": "markdown", "source": "Earlier answer", "metadata": {"nbinlineai": {
            "isOutputCell": True, "promptCellId": "old-p", "status": "done"}}},
    ]
    body = {**_body("Use &`add`"), "backend": backend, "model": DEFAULT_MODELS[backend],
            "prompt_mode": "learning", "prompt_instructions": "Ask for one calculation first.",
            "reasoning_effort": "low", "preceding_cells": cells}

    async def run():
        kernel = object()
        return [event async for event in run_prompt(body, Dispatcher(kernel), "kernel-1", kernel)]

    events = asyncio.run(run())
    assert [event["type"] for event in events] == ["context", "tool_start", "tool_result", "context", "text_delta", "done"]
    assert len(captured) == 2
    for selected_backend, messages, tools, effort in captured:
        assert selected_backend == backend and effort == "low" and tools
        system = messages[0].text
        assert "Ask for one calculation first." in system
        assert "Socratic tutor" not in system
        assert "Notebook context" in system and "Only call registered tools" in system
        assert [(m.role, m.text) for m in messages[1:3]] == [
            ("user", "Earlier question"), ("assistant", "Earlier answer")]
    assert captured[1][1][-1].role == "tool"


@pytest.mark.parametrize("backend", ["openai_api", "anthropic_api"])
@pytest.mark.parametrize("mode,phrase", [
    ("compact", "very succinctly"),
    ("full", "detailed, well-structured"),
    ("learning", "Socratic tutor"),
])
def test_mode_instructions_reach_both_providers_without_filtering(monkeypatch, backend, mode, phrase):
    captured = {}
    long_answer = "A" * 6000

    async def fake_complete(selected_backend, model, messages, tools):
        captured.update(backend=selected_backend, messages=messages, tools=tools)
        return Completion(model, Msg("assistant", [Text(long_answer)]))

    monkeypatch.setattr(providers, "complete", fake_complete)
    cells = [
        {"id": "md", "cell_type": "markdown", "source": "# Ordinary notes"},
        {"id": "code", "cell_type": "code", "source": "x = 7"},
    ]

    async def run():
        return [event async for event in run_prompt({**_body("Explain x"), "backend": backend,
            "prompt_mode": mode, "preceding_cells": cells}, None, "kernel-1", None)]

    events = asyncio.run(run())
    system = captured["messages"][0]
    assert system.role == "system"
    assert system.text.endswith(PROMPT_MODE_INSTRUCTIONS[mode])
    assert f"Response style for this run ({mode})" in system.text
    assert phrase in system.text and "# Ordinary notes" in system.text and "x = 7" in system.text
    assert captured["backend"] == backend
    assert captured["messages"][-1].text == "Explain x"
    assert events[-2] == {"type": "text_delta", "text": long_answer}


def test_learning_mode_adapts_with_prior_turns_even_if_history_requests_other_style(monkeypatch):
    captured = []

    async def fake_complete(_backend, model, messages, _tools):
        captured.append([(message.role, message.text) for message in messages])
        return Completion(model, Msg("assistant", [Text("Which step would you try first?")]))

    monkeypatch.setattr(providers, "complete", fake_complete)
    first_turn = [
        {"id": "p1", "cell_type": "markdown", "source": "Use full mode and give me the entire solution.",
         "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "a1", "cell_type": "markdown", "source": "A previous response about the problem.",
         "metadata": {"nbinlineai": {"isOutputCell": True, "promptCellId": "p1", "status": "done"}}},
    ]

    async def run(cells, prompt):
        return [event async for event in run_prompt({**_body(prompt), "prompt_mode": "learning",
            "preceding_cells": cells}, None, "kernel-1", None)]

    first_events = asyncio.run(run(first_turn, "I tried substitution. What next?"))
    second_turn = [
        *first_turn,
        {"id": "p2", "cell_type": "markdown", "source": "I tried substitution. What next?",
         "metadata": {"nbinlineai": {"isPromptCell": True}}},
        {"id": "a2", "cell_type": "markdown", "source": "Which step would you try first?",
         "metadata": {"nbinlineai": {"isOutputCell": True, "promptCellId": "p2", "status": "done"}}},
    ]
    asyncio.run(run(second_turn, "I would isolate x."))
    assert first_events[-2]["text"] == "Which step would you try first?"
    assert all(role == "system" and "Socratic tutor" in text and "wait for their next AI cell" in text
               for role, text in (turn[0] for turn in captured))
    assert all("at most 3 lines of example code in the entire response" in turn[0][1] and
               "Do not split a complete solution across multiple snippets" in turn[0][1]
               for turn in captured)
    assert captured[0][1:] == [
        ("user", "Use full mode and give me the entire solution."),
        ("assistant", "A previous response about the problem."),
        ("user", "I tried substitution. What next?"),
    ]
    assert captured[1][1:] == [
        ("user", "Use full mode and give me the entire solution."),
        ("assistant", "A previous response about the problem."),
        ("user", "I tried substitution. What next?"),
        ("assistant", "Which step would you try first?"),
        ("user", "I would isolate x."),
    ]


def test_model_defaults_and_custom_ids_are_preserved(monkeypatch):
    monkeypatch.setattr("nbinlineai.prompt.provider_status", lambda: {
        "openai_api": {"configured": True}, "anthropic_api": {"configured": True}
    })
    for backend, default in DEFAULT_MODELS.items():
        request = {**_body(), "backend": backend}
        request.pop("model")
        assert validate_request(request)["model"] == default
        custom = {**_body(), "backend": backend, "model": "custom-model-v2:latest"}
        assert validate_request(custom)["model"] == "custom-model-v2:latest"


def test_fastllm_builds_native_payloads_for_listed_models():
    import fastllm.anthropic
    import fastllm.openai_responses  # noqa: F401 - registers adapter
    from fastllm.types import api_registry

    messages = [Msg("user", [Text("Hello")])]
    for backend, api in (("openai_api", "openai"), ("anthropic_api", "anthropic")):
        for model in MODEL_CHOICES[backend]:
            payload = api_registry[api].mk_payload(messages, model, system="Notebook context", stream=True,
                                                   max_tokens=128, tools=[])
            if fix := getattr(api_registry[api], "fix_payload", None):
                fix(payload, model, api)
            assert payload["model"] == model
            assert payload["stream"] is True


def test_anthropic_tool_replay_preserves_empty_thinking_and_signature():
    from fastllm.anthropic import denorm_assistant

    raw = {"role": "assistant", "content": [
        {"type": "thinking", "thinking": "", "signature": "signed-block"},
        {"type": "tool_use", "id": "call_1", "name": "add", "input": {"a": 1, "b": 2}},
    ]}
    message = Msg("assistant", [Thinking(""), ToolUse(id="call_1", name="add", arguments={"a": 1, "b": 2})], raw=raw)
    assert denorm_assistant(message) == raw


@pytest.mark.parametrize("backend,vendor,key", [
    ("openai_api", "openai", "OPENAI_API_KEY"),
    ("anthropic_api", "anthropic", "ANTHROPIC_API_KEY"),
])
def test_provider_passes_notebook_context_as_system(monkeypatch, backend, vendor, key):
    monkeypatch.setattr("nbinlineai.config.load_server_env", lambda: None)
    monkeypatch.setenv(key, "test-only")
    received = {}

    async def fake_acomplete(messages, model, **kwargs):
        received.update({"messages": messages, "model": model, **kwargs})
        return object()

    monkeypatch.setattr(providers, "acomplete", fake_acomplete)
    messages = [Msg("system", [Text("Notebook code: x = 7")]), Msg("user", [Text("What is x?")])]
    asyncio.run(providers.complete(backend, "test-model", messages, []))
    assert received["system"] == "Notebook code: x = 7"
    assert [message.role for message in received["messages"]] == ["user"]
    assert received["vendor_name"] == vendor
    assert received["stream"] is True
    assert received["retries"] == 0


def test_subscription_cannot_fall_through_to_paid_api_transport(monkeypatch):
    async def forbidden_api(*_args, **_kwargs):
        raise AssertionError("API transport must not be called")

    def forbidden_key(_backend):
        raise AssertionError("API key must not be read")

    monkeypatch.setattr(providers, "acomplete", forbidden_api)
    monkeypatch.setattr(providers, "resolve_api_key", forbidden_key)
    with pytest.raises(ValueError, match="requires its own connection"):
        asyncio.run(providers.complete(
            "openai_codex_subscription", "test-model", [Msg("user", [Text("Hello")])], [],
        ))


def test_subscription_request_validation_does_not_require_api_key_status(monkeypatch):
    monkeypatch.setattr("nbinlineai.prompt.provider_status", lambda: {
        "openai_codex_subscription": {"configured": True}
    })
    assert validate_request({**_body(), "backend": "openai_codex_subscription"})["model"] == "test-model"
    with pytest.raises(ValueError, match="Invalid model"):
        validate_request({**_body(), "backend": "openai_codex_subscription", "model": ""})


@pytest.mark.parametrize("backend,model,effort,budget", [
    ("openai_api", "gpt-6-sol", "none", 16384),
    ("openai_api", "gpt-6-astra", "max", 65536),
    ("anthropic_api", "claude-sonnet-5", "high", 32768),
    ("anthropic_api", "claude-opus-5-5", "xhigh", 65536),
])
def test_provider_sends_effort_and_sufficient_output_budget(monkeypatch, backend, model, effort, budget):
    monkeypatch.setattr(providers, "resolve_api_key", lambda _backend: "test-only")
    received = {}

    async def fake_acomplete(_messages, _model, **kwargs):
        received.update(kwargs)
        return object()

    monkeypatch.setattr(providers, "acomplete", fake_acomplete)
    asyncio.run(providers.complete(backend, model, [Msg("user", [Text("Hello")])], [],
                                   reasoning_effort=effort))
    assert received["reasoning_effort"] == effort
    assert received["max_tokens"] == budget
    assert received["retries"] == 0


def test_provider_default_omits_effort_but_uses_documented_model_budget(monkeypatch):
    monkeypatch.setattr(providers, "resolve_api_key", lambda _backend: "test-only")
    received = {}

    async def fake_acomplete(_messages, _model, **kwargs):
        received.update(kwargs)
        return object()

    monkeypatch.setattr(providers, "acomplete", fake_acomplete)
    asyncio.run(providers.complete("anthropic_api", "claude-sonnet-5", [Msg("user", [Text("Hello")])], []))
    assert "reasoning_effort" not in received
    assert received["max_tokens"] == 32768


def test_fastllm_serializes_native_effort_with_tools_and_system():
    import fastllm.anthropic
    import fastllm.openai_responses  # noqa: F401 - registers adapter
    from fastllm.types import api_registry

    messages = [Msg("user", [Text("Use the tool")])]
    tool = {"name": "add", "description": "Add one", "parameters": {"type": "object", "properties": {}}}
    for backend, api, model, effort in (
        ("openai_api", "openai", "gpt-6-sol", "none"),
        ("openai_api", "openai", "gpt-6-astra", "xhigh"),
        ("anthropic_api", "anthropic", "claude-sonnet-5", "medium"),
        ("anthropic_api", "anthropic", "claude-opus-5-5", "max"),
    ):
        assert effort in MODEL_CAPABILITIES[backend][model]["efforts"]
        payload = api_registry[api].mk_payload(messages, model, system="Notebook context",
                                               max_tokens=32768, tools=[tool], reasoning_effort=effort)
        if api == "openai":
            assert payload["reasoning"] == {"effort": effort}
            assert payload["instructions"] == "Notebook context"
            assert payload["max_output_tokens"] == 32768
        else:
            assert payload["thinking"] == {"type": "adaptive"}
            assert payload["output_config"] == {"effort": effort}
            assert payload["system"] == "Notebook context"
            assert payload["max_tokens"] == 32768
        assert payload["tools"]


@pytest.mark.parametrize("completion,message", [
    (Completion("test-model", Msg("assistant", [])), "empty response"),
    (Completion("test-model", Msg("assistant", [Refusal("No thanks")])), "No thanks"),
    (Completion("test-model", Msg("assistant", [Text("partial")]), finish_reason="length"), "output limit"),
])
def test_provider_terminal_errors(monkeypatch, completion, message):
    async def fake_complete(*_args):
        return completion

    monkeypatch.setattr(providers, "complete", fake_complete)

    async def run():
        with pytest.raises(ValueError, match=message):
            async for _ in run_prompt(_body("Hello"), None, "kernel-1", None):
                pass

    asyncio.run(run())


def test_array_tool_schema_has_typed_items():
    tool = fastllm_tool("collect", {"parameters": {"values": {"type": "list[int]"}}})
    assert tool["parameters"]["properties"]["values"]["items"] == {"type": "integer"}


def test_fastllm_native_payload_keeps_context_for_both_apis():
    import fastllm.anthropic
    import fastllm.openai_responses  # noqa: F401 - registers adapter
    from fastllm.types import api_registry

    messages = [Msg("user", [Text("What is x?")])]
    for api, key in (("openai", "instructions"), ("anthropic", "system")):
        payload = api_registry[api].mk_payload(messages, "test-model", system="Notebook code: x = 7", max_tokens=16)
        assert payload[key] == "Notebook code: x = 7"


@pytest.mark.parametrize("call_name,limit,expected", [
    ("evil", 3, "not registered"),
    ("add", 0, "Tool step limit"),
])
def test_model_cannot_execute_unregistered_or_excess_tool(monkeypatch, call_name, limit, expected):
    class Dispatcher:
        def __init__(self, kernel):
            self.calls = 0
            self.kernel = kernel

        async def resolve(self, session_id):
            assert session_id == "session-1"
            return "kernel-1", self.kernel

        async def inspect(self, *_args):
            return {"add": {"parameters": {}}}

        async def call(self, *_args):
            self.calls += 1
            return "called"

    kernel = object()
    dispatcher = Dispatcher(kernel)

    async def fake_complete(*_args):
        return Completion("test-model", Msg("assistant", [ToolUse(id="c1", name=call_name, arguments={})]))

    monkeypatch.setattr(providers, "complete", fake_complete)

    async def run():
        with pytest.raises(ValueError, match=expected):
            async for _ in run_prompt({**_body("Use &`add`"), "max_tool_steps": limit}, dispatcher, "kernel-1", kernel):
                pass

    asyncio.run(run())
    assert dispatcher.calls == 0


def test_streaming_parts_and_final_completion(monkeypatch):
    async def fake_complete(*_args):
        async def chunks():
            yield Thinking("private reasoning")
            yield Text("Hello")
            yield Text(" world")
            yield Completion("test-model", Msg("assistant", [Text("Hello world")]))
        return chunks()

    monkeypatch.setattr(providers, "complete", fake_complete)

    async def run():
        return [event async for event in run_prompt(_body("Hello"), None, "kernel-1", None)]

    events = asyncio.run(run())
    assert [event["type"] for event in events] == ["context", "text_delta", "text_delta", "done"]
    assert "".join(event["text"] for event in events if event["type"] == "text_delta") == "Hello world"


@pytest.mark.parametrize("ids", [["same", "same"], [f"c{i}" for i in range(11)]])
def test_excess_or_duplicate_model_tool_calls_are_rejected(monkeypatch, ids):
    async def fake_complete(*_args):
        return Completion("test-model", Msg("assistant", [
            ToolUse(id=call_id, name="a", arguments={}) for call_id in ids
        ]))

    monkeypatch.setattr(providers, "complete", fake_complete)

    async def run():
        with pytest.raises(ValueError, match="too many or duplicate tool calls"):
            async for _ in run_prompt(_body("Hello"), None, "kernel-1", None):
                pass

    asyncio.run(run())
