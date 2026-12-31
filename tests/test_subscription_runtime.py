"""Deterministic boundaries for the private ChatGPT App Server adapter."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

import pytest
from aidialog.msg_parts import Msg, Refusal, Text

from nbinlineai import subscription_runtime as runtime


def _tool() -> dict:
    return {"type": "function", "name": "add", "description": "Add one number",
            "parameters": {"type": "object", "properties": {"n": {"type": "integer"}},
                           "required": ["n"]}, "strict": False}


def _scope(root: Path) -> dict:
    working = root / "notebooks"
    working.mkdir()
    return {"session_id": "s1", "notebook_path": "notebooks/a.ipynb",
            "working_folder": str(working), "project_root": str(root),
            "file_access_root": str(root), "access": "project"}


def test_round_cost_counts_exact_double_escaped_host_payload():
    messages = [Msg("user", [Text('line one\n"quoted"')])]
    tools = [_tool()]
    text = runtime._round_text(messages, tools)
    expected = runtime._compact({
        "baseInstructions": runtime.ROUND_INSTRUCTIONS,
        "input": [{"type": "text", "text": text}],
        "outputSchema": runtime.OUTPUT_SCHEMA,
    })
    assert runtime.round_wire_cost(messages, tools) == (
        len(expected) + runtime.RPC_METADATA_RESERVE
    )
    assert len(expected) > len(text) + len(runtime.ROUND_INSTRUCTIONS)


def test_structured_answer_refusal_and_group_are_strictly_decoded():
    answer = runtime._decode_plan("gpt-6-sol", json.dumps({
        "kind": "answer", "text": "Done", "reason": None, "calls": [],
    }), [_tool()])
    assert answer.message.text == "Done"
    refusal = runtime._decode_plan("gpt-6-sol", json.dumps({
        "kind": "refusal", "text": None, "reason": "Cannot help", "calls": [],
    }), [_tool()])
    assert isinstance(refusal.message.content[0], Refusal)
    plan = runtime._decode_plan("gpt-6-sol", json.dumps({
        "kind": "tools", "text": None, "reason": None,
        "calls": [{"id": "c1", "name": "add", "arguments_json": '{"n":1}'}],
    }), [_tool()])
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].arguments == {"n": 1}
    assert plan.tool_calls[0].server is False
    for payload in (
        {"kind": "tools", "text": None, "reason": None,
         "calls": [{"id": "c1", "name": "unknown", "arguments_json": "{}"}]},
        {"kind": "answer", "text": "X", "reason": None, "calls": [{}]},
        {"kind": "tools", "text": None, "reason": None,
         "calls": [{"id": "c1", "name": "add", "arguments_json": "[]"}]},
    ):
        with pytest.raises(runtime.SubscriptionRuntimeError):
            runtime._decode_plan("gpt-6-sol", json.dumps(payload), [_tool()])


def test_child_environment_excludes_provider_and_host_overrides(monkeypatch, tmp_path):
    for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL",
                 "CODEX_APP_TOOLS_PIPE_PATH", "AWS_WEB_IDENTITY_TOKEN_FILE",
                 "AZURE_OPENAI_API_KEY", "CODEX_HOME", "CHATGPT_BASE_URL"):
        monkeypatch.setenv(name, "SYNTHETIC_POISON")
    clean = runtime._clean_env(tmp_path)
    assert clean["CODEX_HOME"] == str(tmp_path)
    assert clean["HOME"] == str(tmp_path)
    assert "SYNTHETIC_POISON" not in clean.values()
    command = runtime._command(Path("/synthetic/codex"))
    assert 'model_provider="openai"' in command
    assert "features.goals=false" in command
    assert "skills.include_instructions=false" in command


def test_managed_state_rejects_custom_runtime_config(tmp_path):
    home = runtime._state_home(tmp_path / "private")
    (home / "config.toml").write_text(
        '[model_providers.openai]\nbase_url = "https://example.invalid"\n'
    )
    with pytest.raises(runtime.SubscriptionRuntimeError, match="unsupported configuration"):
        runtime._state_home(home)


def _credit_snapshot(**changes):
    snapshot = {
        "primary": {"usedPercent": 100, "resetsAt": 1800000000},
        "rateLimitReachedType": "rate_limit_reached",
        "credits": {"hasCredits": True, "unlimited": False, "balance": "7.25"},
        "spendControlReached": False,
        "individualLimit": None,
    }
    snapshot.update(changes)
    return snapshot


@pytest.mark.parametrize(("changes", "eligible"), [
    ({}, True),
    ({"rateLimitReachedType": None}, False),
    ({"rateLimitReachedType": "workspace_owner_credits_depleted"}, False),
    ({"rateLimitReachedType": "workspace_member_credits_depleted"}, False),
    ({"rateLimitReachedType": "workspace_owner_usage_limit_reached"}, False),
    ({"rateLimitReachedType": "workspace_member_usage_limit_reached"}, False),
    ({"rateLimitReachedType": "unrecognized"}, False),
    ({"spendControlReached": True}, False),
    ({"spendControlReached": None}, False),
    ({"individualLimit": {"remainingPercent": 0}}, False),
    ({"individualLimit": {"remainingPercent": 1, "limit": "10", "used": "9",
                          "resetsAt": 1800000000}}, False),
    ({"individualLimit": {"remainingPercent": 1}}, False),
    ({"individualLimit": {"remainingPercent": 1, "limit": "garbage", "used": "nonsense",
                          "resetsAt": 1800000000}}, False),
    ({"individualLimit": {"remainingPercent": 101}}, False),
    ({"individualLimit": {"remainingPercent": "1"}}, False),
    ({"credits": {"hasCredits": False, "unlimited": False, "balance": "5"}}, False),
    ({"credits": {"hasCredits": True, "unlimited": False, "balance": "0"}}, False),
    ({"credits": {"hasCredits": True, "unlimited": False, "balance": "invalid"}}, False),
    ({"credits": {"hasCredits": True, "unlimited": False, "balance": None}}, False),
    ({"credits": {"hasCredits": True, "unlimited": False, "balance": 5}}, False),
    ({"credits": {"hasCredits": True, "unlimited": True, "balance": None}}, True),
    ({"credits": {"hasCredits": True, "unlimited": None, "balance": "5"}}, False),
    ({"credits": None}, False),
])
def test_existing_credit_admission_requires_consistent_pinned_snapshot(changes, eligible):
    assert runtime._existing_credits_eligible(_credit_snapshot(**changes)) is eligible


def test_missing_individual_limit_is_not_explicit_no_limit():
    snapshot = _credit_snapshot()
    snapshot.pop("individualLimit")
    assert runtime._existing_credits_eligible(snapshot) is False


def test_included_quota_exhaustion_with_existing_credits_stays_connected(tmp_path, monkeypatch):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / "private")

        class Client:
            async def request(self, method, params, **kwargs):
                assert method == "account/rateLimits/read"
                return {"ordinaryUsageAllowed": False,
                        "rateLimits": _credit_snapshot()}

        async def account():
            return {"type": "chatgpt", "email": "student@example.test"}

        async def control():
            return Client()

        async def models():
            return [{"id": "gpt-6-sol", "efforts": [], "input_modalities": ["text"]}]

        monkeypatch.setattr(manager, "_account", account)
        monkeypatch.setattr(manager, "_ensure_control", control)
        monkeypatch.setattr(manager, "_models", models)
        usage = await manager.usage()
        assert usage["state"] == "available"
        assert usage["remaining_percent"] == 0
        assert "credits may be used" in usage["message"]
        status = await manager.status()
        assert status["state"] == "connected"
        assert status["usage"] == usage
        async def past_quota_check():
            raise runtime.SubscriptionRuntimeError("past quota check")
        monkeypatch.setattr(manager, "_models", past_quota_check)
        project = tmp_path / "project"
        project.mkdir()
        with pytest.raises(runtime.SubscriptionRuntimeError, match="past quota check"):
            await manager.complete_round(
                "gpt-6-sol", [Msg("user", [Text("Synthetic")])], [],
                reasoning_effort=None, scope=_scope(project), run_id="credit-admission")

    asyncio.run(check())


def test_credit_fallback_never_displays_remaining_included_usage(tmp_path, monkeypatch):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / "private")

        class Client:
            async def request(self, method, params, **kwargs):
                return {"ordinaryUsageAllowed": False, "rateLimits": _credit_snapshot(
                    primary={"usedPercent": 50, "resetsAt": 1800000000})}

        async def account():
            return {"type": "chatgpt"}

        async def control():
            return Client()

        monkeypatch.setattr(manager, "_account", account)
        monkeypatch.setattr(manager, "_ensure_control", control)
        usage = await manager.usage()
        assert usage["state"] == "available"
        assert usage["remaining_percent"] == 0
        assert "Included usage is exhausted" in usage["message"]

    asyncio.run(check())


def test_exhausted_quota_without_eligible_credits_stays_limited(tmp_path, monkeypatch):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / "private")

        class Client:
            async def request(self, method, params, **kwargs):
                return {"ordinaryUsageAllowed": False, "rateLimits": _credit_snapshot(
                    rateLimitReachedType="workspace_member_usage_limit_reached")}

        async def account():
            return {"type": "chatgpt"}

        async def control():
            return Client()

        monkeypatch.setattr(manager, "_account", account)
        monkeypatch.setattr(manager, "_ensure_control", control)
        usage = await manager.usage()
        assert usage["state"] == "limited"
        assert usage["remaining_percent"] == 0
        assert "message" not in usage
        async def unexpected_model_list():
            raise AssertionError("quota denial must precede model discovery")
        monkeypatch.setattr(manager, "_models", unexpected_model_list)
        project = tmp_path / "project"
        project.mkdir()
        with pytest.raises(runtime.SubscriptionRuntimeError, match="usage limit reached"):
            await manager.complete_round(
                "gpt-6-sol", [Msg("user", [Text("Synthetic")])], [],
                reasoning_effort=None, scope=_scope(project), run_id="limited")

    asyncio.run(check())


FAKE_SERVER = r'''#!/usr/bin/env python3
import hashlib
import json
import os
import sys

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

for line in sys.stdin:
    item = json.loads(line)
    if "id" not in item:
        continue
    method = item.get("method")
    params = item.get("params") or {}
    if method == "initialize":
        result = {}
    elif method == "account/read":
        result = {"account": {"type": "chatgpt", "email": "student@example.test"}}
    elif method == "model/list":
        result = {"data": [{"id": "gpt-6-sol", "model": "gpt-6-sol", "hidden": False,
                 "displayName": "Test model", "supportedReasoningEfforts": [
                     {"reasoningEffort": "medium", "description": "Test"}],
                 "defaultReasoningEffort": "medium"}], "nextCursor": None}
    elif method == "account/rateLimits/read":
        result = {"ordinaryUsageAllowed": True, "rateLimits": {
                  "primary": {"usedPercent": 25, "resetsAt": 1800000000}}}
    elif method == "account/login/start":
        result = {"loginId": "login-1", "authUrl": "https://auth.example.test/start"}
    elif method == "thread/start":
        if (os.getcwd() != os.environ["CODEX_HOME"] or
                "cwd" in params or params.get("modelProvider") != "openai" or
                params.get("environments") != [] or
                params.get("dynamicTools") != [] or
                not params.get("ephemeral")):
            send({"id": item["id"], "error": {"code": -1}})
            continue
        result = {"thread": {"id": "thread-1", "modelProvider": "openai",
                              "ephemeral": True}}
    elif method == "turn/start":
        if len(params.get("input", [])) == 2:
            image = params["input"][1]
            if image.get("type") != "localImage" or not os.path.isfile(image.get("path", "")):
                send({"id": item["id"], "error": {"code": -1}})
                continue
            with open(image["path"], "rb") as stream:
                image_data = stream.read()
            with open(os.path.join(os.environ["CODEX_HOME"], "seen-image.json"), "w") as proof:
                json.dump({"path": image["path"], "sha256": hashlib.sha256(image_data).hexdigest(),
                           "detail": image.get("detail"),
                           "text_has_data_url": "data:image" in params["input"][0]["text"]}, proof)
        result = {"turn": {"id": "turn-1"}}
    else:
        result = {}
    send({"id": item["id"], "result": result})
    if method == "turn/start":
        content = params["input"][0]["text"]
        if "WAIT_FOREVER" in content:
            continue
        if "AUTH_FAIL" in content:
            send({"method": "error", "params": {"threadId": "thread-1",
                  "turnId": "turn-1", "willRetry": False,
                  "error": {"message": "private provider payload",
                            "codexErrorInfo": "unauthorized"}}})
            continue
        if "NATIVE_REFUSAL" in content:
            send({"method": "rawResponseItem/completed", "params": {
                  "threadId": "thread-1", "turnId": "turn-1", "item": {
                      "type": "message", "role": "assistant", "content": [
                          {"type": "refusal", "refusal": "Synthetic refusal"}]}}})
            send({"method": "turn/completed", "params": {"threadId": "thread-1",
                  "turn": {"id": "turn-1", "status": "completed"}}})
            continue
        payload = {"kind": "answer", "text": "OK", "reason": None, "calls": []}
        send({"method": "item/completed", "params": {"threadId": "thread-1",
              "turnId": "turn-1", "item": {"type": "agentMessage",
              "text": json.dumps(payload)}}})
        send({"method": "turn/completed", "params": {"threadId": "thread-1",
              "turn": {"id": "turn-1", "status": "completed"}}})
'''


def test_round_uses_private_cwd_and_cancels_only_its_child(tmp_path, monkeypatch):
    asyncio.run(_exercise_private_rounds(tmp_path, monkeypatch))


def test_native_local_image_uses_exact_private_file_and_cleans_on_completion_and_cancel(tmp_path, monkeypatch):
    asyncio.run(_exercise_native_image(tmp_path, monkeypatch))


@pytest.mark.parametrize(('wire_modalities', 'expected'), [
    (None, ['text', 'image']),
    ([], []),
    (['text'], ['text']),
    (['text', 'image'], ['text', 'image']),
    ('image', []),
    (['text', {'unexpected': 'object'}], []),
])
def test_pinned_subscription_model_modality_fallback_is_fail_closed(tmp_path, monkeypatch,
                                                                    wire_modalities, expected):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / 'private')

        class Client:
            async def request(self, method, params):
                assert method == 'model/list'
                model = {'id': 'gpt-6-sol', 'model': 'gpt-6-sol', 'hidden': False}
                if wire_modalities is not None:
                    model['inputModalities'] = wire_modalities
                return {'data': [model, {'id': 'custom-model', 'model': 'custom-model'}],
                        'nextCursor': None}

        async def control():
            return Client()

        async def bundled():
            return {'gpt-6-sol': {'slug': 'gpt-6-sol'}}

        monkeypatch.setattr(manager, '_ensure_control', control)
        monkeypatch.setattr(manager, '_bundled_models', bundled)
        models = await manager._models()
        assert [model['input_modalities'] for model in models] == ([expected] if 'text' in expected else [])
    asyncio.run(check())


def test_model_discovery_uses_runtime_catalog_and_recommended_default(tmp_path, monkeypatch):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / 'private')
        pages = [
            {'data': [
                {'model': 'future-chatgpt-model', 'isDefault': True,
                 'supportedReasoningEfforts': [{'reasoningEffort': 'low'}, {'reasoningEffort': 'high'}],
                 'defaultReasoningEffort': 'high', 'inputModalities': ['text']},
                {'model': 'hidden-model', 'hidden': True},
            ], 'nextCursor': 'more'},
            {'data': [
                {'model': 'image-only', 'inputModalities': ['image']},
                {'model': 'not-in-bundle'},
                {'model': 'gpt-6-sol', 'defaultReasoningEffort': 'ultra',
                 'supportedReasoningEfforts': [{'reasoningEffort': 'medium'}]},
            ], 'nextCursor': None},
        ]

        class Client:
            async def request(self, method, params):
                assert method == 'model/list'
                assert params['includeHidden'] is False
                return pages.pop(0)

        async def control():
            return Client()

        async def bundled():
            return {slug: {'slug': slug} for slug in
                    ('future-chatgpt-model', 'hidden-model', 'image-only', 'gpt-6-sol')}

        monkeypatch.setattr(manager, '_ensure_control', control)
        monkeypatch.setattr(manager, '_bundled_models', bundled)
        models = await manager._models()
        assert [model['id'] for model in models] == ['future-chatgpt-model', 'gpt-6-sol']
        assert models[0]['is_default'] is True
        assert models[0]['default_effort'] == 'high'
        assert models[1]['default_effort'] is None

    asyncio.run(check())


def test_model_access_denial_is_safe_and_does_not_change_selection(tmp_path):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / 'private')
        events = asyncio.Queue()
        await events.put({"method": "turn/completed", "params": {
            "threadId": "thread-one", "turn": {"id": "turn-one", "status": "failed",
                "error": {"codexErrorInfo": "modelNotFound", "message": "private provider detail"}}}})
        client = type('Client', (), {'notifications': events})()
        with pytest.raises(runtime.SubscriptionRuntimeError, match="model is unavailable") as exc:
            await manager._wait_round(client, 'thread-one', 'turn-one', 'future-chatgpt-model', [])
        assert 'private provider detail' not in str(exc.value)
        assert manager._auth_expired is False

    asyncio.run(check())


def test_status_discovers_models_again_after_account_change(tmp_path, monkeypatch):
    async def check():
        manager = runtime.SubscriptionRuntime(state_directory=tmp_path / 'private')
        current = {'email': 'first@example.test', 'model': 'first-model'}

        async def account():
            return {'type': 'chatgpt', 'email': current['email']}

        async def models():
            return [{'id': current['model'], 'efforts': [], 'is_default': True,
                     'input_modalities': ['text']}]

        async def usage():
            return {'state': 'unavailable'}

        monkeypatch.setattr(manager, '_account', account)
        monkeypatch.setattr(manager, '_models', models)
        monkeypatch.setattr(manager, 'usage', usage)
        first = await manager.status()
        current.update(email='second@example.test', model='new-model')
        second = await manager.status()
        assert first['account']['email'] == 'first@example.test'
        assert [item['id'] for item in first['models']] == ['first-model']
        assert second['account']['email'] == 'second@example.test'
        assert [item['id'] for item in second['models']] == ['new-model']

    asyncio.run(check())


async def _exercise_native_image(tmp_path, monkeypatch):
    fake = tmp_path / 'fake_image_server.py'
    fake.write_text(FAKE_SERVER)
    monkeypatch.setattr(runtime, '_command', lambda *_: [sys.executable, str(fake)])
    manager = runtime.SubscriptionRuntime(state_directory=tmp_path / 'private', binary=fake)

    async def bundled():
        return {'gpt-6-sol': {'slug': 'gpt-6-sol', 'tool_mode': 'code_mode_only'}}

    monkeypatch.setattr(manager, '_bundled_models', bundled)
    project = tmp_path / 'project'
    project.mkdir()
    scope = _scope(project)
    image = b'\x89PNG\r\n\x1a\nsynthetic-image-bytes'
    digest = hashlib.sha256(image).hexdigest()
    answer = await manager.complete_round(
        'gpt-6-sol', [Msg('user', [Text('What is shown?')])], [], reasoning_effort=None,
        scope=scope, run_id='image-round', image=image, image_mime='image/png',
        image_sha256=digest, image_detail='high')
    assert answer.message.text == 'OK'
    proof_file = tmp_path / 'private' / 'seen-image.json'
    proof = json.loads(proof_file.read_text())
    assert proof['sha256'] == digest and proof['detail'] == 'high'
    assert proof['text_has_data_url'] is False
    assert not Path(proof['path']).exists()

    proof_file.unlink()
    waiting = asyncio.create_task(manager.complete_round(
        'gpt-6-sol', [Msg('user', [Text('WAIT_FOREVER')])], [], reasoning_effort=None,
        scope=scope, run_id='image-cancel', image=image, image_mime='image/png',
        image_sha256=digest))
    for _ in range(200):
        if proof_file.exists():
            break
        await asyncio.sleep(0.01)
    assert proof_file.exists()
    pending_path = Path(json.loads(proof_file.read_text())['path'])
    assert pending_path.exists()
    await manager.cancel('image-cancel')
    with pytest.raises(asyncio.CancelledError):
        await waiting
    assert not pending_path.exists()
    await manager.close()


async def _exercise_private_rounds(tmp_path, monkeypatch):
    fake = tmp_path / "fake_server.py"
    fake.write_text(FAKE_SERVER)
    monkeypatch.setattr(runtime, "_command", lambda *_: [sys.executable, str(fake)])
    manager = runtime.SubscriptionRuntime(state_directory=tmp_path / "private", binary=fake)
    async def bundled():
        return {"gpt-6-sol": {"slug": "gpt-6-sol", "tool_mode": "code_mode_only"}}
    monkeypatch.setattr(manager, "_bundled_models", bundled)
    project = tmp_path / "project"
    project.mkdir()
    scope = _scope(project)
    (project / ".codex").mkdir()
    (project / ".codex" / "config.toml").write_text(
        'developer_instructions = "POISONED_PROJECT_CONFIG_MARKER"\n'
    )
    status = await manager.status()
    assert status["auth_mode"] == "chatgpt"
    assert status["configured"] is True
    assert status["models"][0]["id"] == "gpt-6-sol"
    assert status["usage"]["remaining_percent"] == 75
    original_usage = manager.usage
    async def limited_usage():
        return {"state": "limited", "remaining_percent": 0}
    monkeypatch.setattr(manager, "usage", limited_usage)
    assert (await manager.status())["state"] == "limited"
    monkeypatch.setattr(manager, "usage", original_usage)
    waiting = asyncio.create_task(manager.complete_round(
        "gpt-6-sol", [Msg("user", [Text("WAIT_FOREVER")])], [_tool()],
        reasoning_effort="medium", scope=scope, run_id="waiting",
    ))
    for _ in range(100):
        if "waiting" in manager._runs:
            break
        await asyncio.sleep(0.01)
    answer = await manager.complete_round(
        "gpt-6-sol", [Msg("user", [Text("Answer")])], [],
        reasoning_effort=None, scope=scope, run_id="sibling",
    )
    assert answer.message.text == "OK"
    refusal = await manager.complete_round(
        "gpt-6-sol", [Msg("user", [Text("NATIVE_REFUSAL")])], [],
        reasoning_effort=None, scope=scope, run_id="native-refusal",
    )
    assert isinstance(refusal.message.content[0], Refusal)
    await asyncio.gather(manager.cancel("waiting"), manager.cancel("waiting"))
    with pytest.raises(asyncio.CancelledError):
        await waiting
    with pytest.raises(runtime.SubscriptionRuntimeError, match="sign-in expired") as expired:
        await manager.complete_round(
            "gpt-6-sol", [Msg("user", [Text("AUTH_FAIL")])], [],
            reasoning_effort=None, scope=scope, run_id="expired",
        )
    assert "private provider payload" not in str(expired.value)
    assert (await manager.status())["state"] == "expired"
    await manager.disconnect()
    assert not manager._runs
    assert (await manager.status())["configured"] is False
    with pytest.raises(runtime.SubscriptionRuntimeError, match="disconnected"):
        await manager.complete_round(
            "gpt-6-sol", [Msg("user", [Text("Answer")])], [],
            reasoning_effort=None, scope=scope, run_id="blocked",
        )
    with pytest.raises(runtime.SubscriptionRuntimeError, match="device sign-in"):
        await manager.start_login("device")
    assert (await manager.status())["configured"] is False
    login = await manager.start_login("browser")
    assert login["login_id"] == "login-1"
    assert (await manager.status())["state"] == "connecting"
    await manager.cancel_login("login-1")
    assert (await manager.status())["configured"] is False
    login = await manager.start_login("browser")
    assert (await manager.status())["state"] == "connecting"
    assert manager._control is not None
    manager._control.notifications.put_nowait({
        "method": "account/login/completed",
        "params": {"loginId": login["login_id"], "success": True},
    })
    assert (await manager.status())["configured"] is True
    await manager.close()
