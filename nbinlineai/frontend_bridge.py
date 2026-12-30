"""Correlate one browser notebook action with an authenticated prompt run."""

import asyncio
import json
import math
import uuid
from dataclasses import dataclass
from typing import Any

from .browser_capture_tools import normalize_capture_action

ACTION_TIMEOUT_SECONDS = 45
MAX_REPLY_CHARS = 4_000
MAX_ERROR_CHARS = 500
MAX_INSERT_CHARS = 8_000
MAX_ACTIVE_RUNS = 64
TERMINAL_ACTIONS = frozenset({"add_code_cell_and_execute", "prompt_and_run", "run_and_prompt"})


class BridgeNotFound(LookupError):
    """A run or action has ended."""


class BridgeConflict(RuntimeError):
    """An action reply has already been accepted."""


@dataclass
class PendingAction:
    """One action awaiting a browser reply."""

    request_id: str
    name: str
    future: asyncio.Future[str | dict[str, Any]]


@dataclass
class PromptRun:
    """Session and kernel binding for one SSE prompt."""

    run_id: str
    session_id: str
    prompt_cell_id: str
    kernel_id: str
    kernel: Any
    pending: PendingAction | None = None


def _text(
    value: Any,  # Value received from a model or browser.
    label: str,  # Field name in a safe validation error.
    maximum: int,  # Maximum accepted character count.
    allow_empty: bool = False,  # Whether empty text is valid.
) -> str:  # Validated string.
    """Validate bounded text without including its value in errors."""
    if (not isinstance(value, str) or len(value) > maximum
            or (not allow_empty and not value.strip())):
        raise ValueError(f"{label} must be text of at most {maximum} characters")
    return value


def _integer(
    value: Any,  # Value received from a model.
    label: str,  # Field name in a safe validation error.
    minimum: int,  # Smallest accepted value.
    maximum: int,  # Largest accepted value.
) -> int:  # Validated integer.
    """Reject booleans and out-of-range action numbers."""
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer from {minimum} to {maximum}")
    return value


def normalize_action(
    name: str,  # Canonical front-end action name.
    arguments: Any,  # Model tool-call arguments.
) -> dict[str, Any]:  # Validated arguments for the browser.
    """Validate an allowlisted browser action before sending it over SSE."""
    if isinstance(arguments, str):
        if len(arguments) > 16_000:
            raise ValueError("Action arguments are too large")
        try:
            arguments = json.loads(arguments)
        except ValueError as exc:
            raise ValueError("Action arguments are invalid JSON") from exc
    if not isinstance(arguments, dict):
        raise TypeError("Action arguments must be a JSON object")
    try:
        size = len(json.dumps(arguments))
    except (TypeError, ValueError) as exc:
        raise ValueError("Action arguments must be JSON values") from exc
    if size > 16_000:
        raise ValueError("Action arguments are too large")
    capture = normalize_capture_action(name, arguments)
    if capture is not None:
        return capture
    browser_fields = {
        'browser_capabilities': set(),
        'operation_status': {'operation_id'},
        'cancel_operation': {'operation_id'},
        'save_media': {'media', 'save_to'},
        'release_media': {'media_id'},
    }
    output_fields = {
        'read_notebook_view': set(), 'read_selection': {'max_chars'},
        'list_outputs': {'cell_id', 'cursor', 'limit'},
        'read_output': {'cell_id', 'output_id', 'revision', 'mime', 'start', 'max_chars'},
        'export_output': {'cell_id', 'output_id', 'revision', 'save_to', 'mime'},
        'list_canvases': {'cell_id', 'output_id', 'revision', 'cursor', 'limit'},
        'capture_canvas': {'canvas', 'save_to', 'max_size'},
        'export_canvas': {'canvas', 'save_to', 'max_size'},
        'start_canvas': {'canvas', 'frame_rate'},
        'capture_notebook_region': {'cell_ids', 'save_to', 'max_size'},
    }
    if name in output_fields:
        if set(arguments) - output_fields[name]:
            raise ValueError(f'Unexpected {name} argument')
        result = dict(arguments)
        if name in ('list_outputs', 'read_output', 'export_output', 'list_canvases'):
            result['cell_id'] = _text(arguments.get('cell_id'), 'cell_id', 200)
        if name in ('read_output', 'export_output', 'list_canvases'):
            result['output_id'] = _text(arguments.get('output_id'), 'output_id', 100)
            result['revision'] = _integer(arguments.get('revision'), 'revision', 0, 1_000_000_000)
        if name in ('list_outputs', 'list_canvases'):
            result['cursor'] = _text(arguments.get('cursor', ''), 'cursor', 100, allow_empty=True)
            result['limit'] = _integer(arguments.get('limit', 10), 'limit', 1, 20)
        if name in ('read_output', 'read_selection'):
            result['max_chars'] = _integer(arguments.get('max_chars', 2000), 'max_chars', 1, 3000)
        if name == 'read_output':
            result['mime'] = _text(arguments.get('mime', 'text/plain'), 'mime', 100)
            result['start'] = _integer(arguments.get('start', 0), 'start', 0, 1_000_000)
        if name == 'export_output':
            result['mime'] = _text(arguments.get('mime', ''), 'mime', 100, allow_empty=True)
        if name in ('capture_canvas', 'export_canvas', 'start_canvas'):
            if not isinstance(arguments.get('canvas'), dict):
                raise ValueError('canvas must be a CanvasRef descriptor')
            canvas = arguments['canvas']
            required = {'canvas_id', 'cell_id', 'output_id', 'revision', 'view_revision'}
            if not required <= set(canvas) or set(canvas) - required - {'width', 'height'}:
                raise ValueError('canvas must be an exact CanvasRef descriptor')
            result['canvas'] = {
                'canvas_id': _text(canvas['canvas_id'], 'canvas_id', 100),
                'cell_id': _text(canvas['cell_id'], 'cell_id', 200),
                'output_id': _text(canvas['output_id'], 'output_id', 100),
                'revision': _integer(canvas['revision'], 'revision', 0, 1_000_000_000),
                'view_revision': _integer(canvas['view_revision'], 'view_revision', 0, 1_000_000_000),
            }
        if name == 'start_canvas':
            result['frame_rate'] = _integer(arguments.get('frame_rate', 30), 'frame_rate', 1, 60)
        if name in ('capture_canvas', 'export_canvas', 'capture_notebook_region'):
            result['max_size'] = _integer(arguments.get('max_size', 1280), 'max_size', 1, 4096)
        if name == 'capture_notebook_region':
            ids = arguments.get('cell_ids')
            if not isinstance(ids, list) or not 1 <= len(ids) <= 12 or len(ids) != len(set(map(str, ids))):
                raise ValueError('cell_ids must contain 1 to 12 distinct IDs')
            result['cell_ids'] = [_text(value, 'cell_id', 200) for value in ids]
        if name in ('export_output', 'capture_canvas', 'export_canvas', 'capture_notebook_region'):
            destination = arguments.get('save_to', 'auto' if name == 'export_canvas' else None)
            result['save_to'] = None if destination is None else _text(destination, 'save_to', 500)
        return result
    if name in browser_fields:
        allowed = browser_fields[name]
        if set(arguments) - allowed or (name != 'save_media' and allowed - set(arguments)):
            raise ValueError(f'Unexpected or missing {name} argument')
        if name in ('operation_status', 'cancel_operation'):
            _text(arguments['operation_id'], 'operation_id', 100)
        if name == 'release_media':
            _text(arguments['media_id'], 'media_id', 100)
        if name == 'save_media':
            if 'media' not in arguments or not isinstance(arguments['media'], dict):
                raise ValueError('media must be a descriptor')
            media = arguments['media']
            if isinstance(media.get('media_id'), str):
                _text(media['media_id'], 'media_id', 100)
            else:
                _text(media.get('path'), 'path', 500)
                _text(media.get('sha256'), 'sha256', 64)
            _text(arguments.get('save_to', 'auto'), 'save_to', 500)
        return arguments
    playback_fields = {
        'choose_file': ({'accept', 'multiple', 'save_to'}, set()),
        'open_media': ({'media'}, {'media'}),
        'play_media': ({'preview_id'}, {'preview_id'}),
        'pause_media': ({'preview_id'}, {'preview_id'}),
        'seek_media': ({'preview_id', 'seconds'}, {'preview_id', 'seconds'}),
        'set_media_volume': ({'preview_id', 'level'}, {'preview_id', 'level'}),
        'close_media': ({'preview_id'}, {'preview_id'}),
        'copy_text': ({'text'}, {'text'}),
        'paste_content': ({'accept', 'save_to'}, set()),
    }
    if name in playback_fields:
        allowed, required = playback_fields[name]
        if set(arguments) - allowed or required - set(arguments):
            raise ValueError(f'Unexpected or missing {name} argument')
        if name == 'choose_file':
            _text(arguments.get('accept', ''), 'accept', 200, allow_empty=True)
            if not isinstance(arguments.get('multiple', False), bool):
                raise ValueError('multiple must be a boolean')
        if name in {'choose_file', 'paste_content'}:
            save_to = arguments.get('save_to')
            if save_to is not None:
                _text(save_to, 'save_to', 500)
        if name == 'paste_content' and arguments.get('accept', 'text,image') not in {
                'text', 'image', 'text,image', 'image,text'}:
            raise ValueError('accept must be text, image, or text,image')
        if name == 'open_media':
            media = arguments['media']
            if not isinstance(media, dict):
                raise ValueError('media must be an exact reference')
            if isinstance(media.get('media_id'), str):
                _text(media['media_id'], 'media_id', 100)
                arguments = {**arguments, 'media': {'media_id': media['media_id']}}
            elif 'path' in media and 'sha256' in media:
                _text(media['path'], 'path', 500)
                _text(media['sha256'], 'sha256', 64)
                if any(ch not in '0123456789abcdef' for ch in media['sha256']) or len(media['sha256']) != 64:
                    raise ValueError('sha256 must be a lowercase SHA-256 digest')
                arguments = {**arguments, 'media': {'path': media['path'], 'sha256': media['sha256']}}
            else:
                raise ValueError('media must contain media_id or exact path and sha256')
        if name in {'play_media', 'pause_media', 'seek_media', 'set_media_volume', 'close_media'}:
            _text(arguments['preview_id'], 'preview_id', 100)
        for key, low, high in (('seconds', 0, 300), ('level', 0, 1)):
            if key in arguments:
                value = arguments[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                    raise ValueError(f'{key} must be finite and from {low} through {high}')
        if name == 'copy_text':
            _text(arguments['text'], 'text', 8_000, allow_empty=True)
        return {
            **({'accept': '', 'multiple': False, 'save_to': None} if name == 'choose_file' else {}),
            **({'accept': 'text,image', 'save_to': None} if name == 'paste_content' else {}),
            **arguments,
        }
    if name in {'extract_frames', 'crop_image', 'annotate_image'}:
        from .browser_playback_tools import _media_ref, _save_to
        from .browser_transform_tools import _annotations, _bounded_number, _coordinate
        required = {'media', 'timestamps'} if name == 'extract_frames' else (
            {'media', 'x', 'y', 'width', 'height'} if name == 'crop_image' else {'media', 'annotations'})
        if required - set(arguments) or set(arguments) - (required | {'save_to'}):
            raise ValueError(f'Unexpected or missing {name} argument')
        normalized = {'media': _media_ref(arguments['media'])}
        if name == 'extract_frames':
            times = arguments['timestamps']
            if not isinstance(times, list) or not 1 <= len(times) <= 12:
                raise ValueError('timestamps must contain 1 through 12 seconds values')
            normalized['timestamps'] = [_bounded_number(value, 'timestamp', 0, 300) for value in times]
        elif name == 'crop_image':
            for key in ('x', 'y', 'width', 'height'):
                normalized[key] = _coordinate(arguments[key], key, positive=key in {'width', 'height'})
        else:
            normalized['annotations'] = _annotations(arguments['annotations'])
        normalized['save_to'] = _save_to(arguments.get('save_to'))
        return normalized
    if name == 'attach_media':
        if set(arguments) - {'media', 'question_cell_id', 'detail'} or not {'media', 'question_cell_id'} <= set(arguments):
            raise ValueError('Unexpected or missing attach_media argument')
        media = arguments['media']
        if not isinstance(media, dict):
            raise ValueError('media must be a descriptor')
        if isinstance(media.get('media_id'), str):
            if set(media) != {'media_id'}:
                raise ValueError('Memory reference must contain only media_id')
            reference = {'media_id': _text(media['media_id'], 'media_id', 100)}
        elif isinstance(media.get('path'), str) and isinstance(media.get('sha256'), str):
            if set(media) != {'path', 'sha256'}:
                raise ValueError('Saved reference must contain only path and sha256')
            reference = {'path': _text(media['path'], 'path', 500),
                         'sha256': _text(media['sha256'], 'sha256', 64)}
        else:
            raise ValueError('media must be a memory or exact saved reference')
        detail = arguments.get('detail', 'auto')
        if detail not in ('auto', 'low', 'high') or not isinstance(detail, str):
            raise ValueError('detail must be auto, low, or high')
        return {'media': reference, 'question_cell_id': _text(arguments['question_cell_id'], 'question_cell_id', 200),
                'detail': detail}
    if name == "list_cells":
        if set(arguments) - {"start", "limit"}:
            raise ValueError("Unexpected list_cells argument")
        return {
            "start": _integer(arguments.get("start", 0), "start", 0, 100_000),
            "limit": _integer(arguments.get("limit", 20), "limit", 1, 50),
        }
    if name == "read_cell":
        if set(arguments) - {"cell_id", "start_line", "end_line"}:
            raise ValueError("Unexpected read_cell argument")
        start = _integer(arguments.get("start_line", 1), "start_line", 1, 1_000_000)
        end = _integer(arguments.get("end_line", 40), "end_line", start, 1_000_000)
        if end - start >= 80:
            raise ValueError("read_cell can request at most 80 lines")
        return {
            "cell_id": _text(arguments.get("cell_id"), "cell_id", 200),
            "start_line": start,
            "end_line": end,
        }
    if name in ("insert_markdown", "insert_code"):
        if set(arguments) - {"content", "after_cell_id"}:
            raise ValueError(f"Unexpected {name} argument")
        return {
            "content": _text(arguments.get("content"), "content", MAX_INSERT_CHARS),
            "after_cell_id": _text(arguments.get("after_cell_id", ""), "after_cell_id", 200,
                                   allow_empty=True),
        }
    if name in TERMINAL_ACTIONS:
        allowed = {"content", "cell_id", "after_cell_id", "prompt"}
        if set(arguments) - allowed:
            raise ValueError(f"Unexpected {name} argument")
        result = {}
        for key in ("content", "cell_id", "after_cell_id", "prompt"):
            if key in arguments:
                if key in {"content", "cell_id"} and arguments[key] == "":
                    continue
                result[key] = _text(arguments[key], key,
                                    16_000 if key == "prompt" else 200 if key.endswith("cell_id") else MAX_INSERT_CHARS,
                                    allow_empty=key == "after_cell_id")
        if name == "prompt_and_run":
            if "prompt" not in result or "content" in result or "cell_id" in result:
                raise ValueError("prompt_and_run requires a prompt and no code target")
        else:
            if ("content" in result) == ("cell_id" in result):
                raise ValueError(f"{name} requires exactly one code source or cell_id")
            if name == "run_and_prompt" and "prompt" not in result:
                raise ValueError("run_and_prompt requires a successor prompt")
            if name == "add_code_cell_and_execute" and "prompt" in result:
                raise ValueError("add_code_cell_and_execute does not accept a successor prompt")
            if "cell_id" in result and result.get("after_cell_id"):
                raise ValueError("after_cell_id is only for newly inserted cells")
        result.setdefault("after_cell_id", "")
        return result
    fields = {
        "find_cells": ({"query", "cell_type", "limit"}, {"query"}),
        "replace_cell": ({"cell_id", "expected_source", "new_source"},
                         {"cell_id", "expected_source", "new_source"}),
        "cell_str_replace": ({"cell_id", "old_str", "new_str", "expected_matches"},
                             {"cell_id", "old_str", "new_str"}),
        "cell_insert_line": ({"cell_id", "line", "content", "expected_source"},
                             {"cell_id", "line", "content", "expected_source"}),
        "cell_replace_lines": ({"cell_id", "start_line", "end_line", "content", "expected_source"},
                               {"cell_id", "start_line", "end_line", "content", "expected_source"}),
        "delete_cell": ({"cell_id", "expected_source"}, {"cell_id", "expected_source"}),
        "move_cell": ({"cell_id", "after_cell_id"}, {"cell_id", "after_cell_id"}),
        "copy_cell": ({"cell_id", "after_cell_id"}, {"cell_id", "after_cell_id"}),
        "split_cell": ({"cell_id", "line", "expected_source"},
                       {"cell_id", "line", "expected_source"}),
        "merge_cells": ({"first_cell_id", "second_cell_id", "expected_first", "expected_second"},
                        {"first_cell_id", "second_cell_id", "expected_first", "expected_second"}),
    }
    if name in fields:
        allowed, required = fields[name]
        if set(arguments) - allowed or required - set(arguments):
            raise ValueError(f"Unexpected or missing {name} argument")
        normalized = {}
        for key, value in arguments.items():
            if key in {"limit", "expected_matches"}:
                normalized[key] = _integer(value, key, 1, 50 if key == "limit" else 1_000)
            elif key in {"line", "start_line", "end_line"}:
                normalized[key] = _integer(value, key, 1, 1_000_000)
            elif key == "cell_type":
                if value not in {"", "code", "markdown", "raw"}:
                    raise ValueError("cell_type must be code, markdown, raw, or empty")
                normalized[key] = value
            else:
                maximum = 200 if key.endswith("cell_id") else MAX_INSERT_CHARS
                normalized[key] = _text(value, key, maximum,
                                        allow_empty=key in {"expected_source", "new_source",
                                                            "new_str", "content", "expected_first",
                                                            "expected_second"})
        if name == "find_cells":
            normalized.setdefault("cell_type", "")
            normalized.setdefault("limit", 20)
            normalized["query"] = _text(normalized["query"], "query", 200)
        if name == "cell_str_replace":
            normalized.setdefault("expected_matches", 1)
        if name == "cell_replace_lines" and normalized["end_line"] < normalized["start_line"]:
            raise ValueError("end_line must not precede start_line")
        return normalized
    raise ValueError("Unsupported front-end action")


class FrontendBridge:
    """Hold short-lived action futures shared by prompt and reply handlers."""

    def __init__(self) -> None:
        """Create an empty server-local run registry."""
        self.runs: dict[str, PromptRun] = {}

    def start(
        self,
        session_id: str,  # Bound Jupyter notebook session.
        prompt_cell_id: str,  # Bound AI prompt model ID.
        kernel_id: str,  # Bound Python kernel ID.
        kernel: Any,  # Bound kernel manager object.
    ) -> PromptRun:  # New active prompt run.
        """Create an unpredictable run ID after session authorization."""
        if len(self.runs) >= MAX_ACTIVE_RUNS:
            raise ValueError("Too many active AI prompts")
        run = PromptRun(uuid.uuid4().hex, session_id, prompt_cell_id, kernel_id, kernel)
        self.runs[run.run_id] = run
        return run

    def prepare(
        self,
        run: PromptRun,  # Active run requesting an action.
        name: str,  # Canonical browser action name.
        arguments: Any,  # Model tool-call arguments.
    ) -> tuple[dict[str, Any], PendingAction]:  # SSE event and pending action.
        """Register one bounded action and build its SSE event."""
        if self.runs.get(run.run_id) is not run:
            raise BridgeNotFound("AI prompt run has ended")
        if run.pending is not None:
            raise BridgeConflict("Another notebook action is pending")
        normalized = normalize_action(name, arguments)
        pending = PendingAction(uuid.uuid4().hex, name, asyncio.get_running_loop().create_future())
        run.pending = pending
        return {
            "type": "frontend_action", "run_id": run.run_id, "request_id": pending.request_id,
            "name": name, "arguments": normalized,
        }, pending

    async def wait(
        self,
        run: PromptRun,  # Active prompt run.
        pending: PendingAction,  # Previously emitted action.
    ) -> str | dict[str, Any]:  # Browser result or terminal handoff receipt.
        """Wait for one reply; expire its ID on timeout or cancellation."""
        try:
            return await asyncio.wait_for(pending.future, ACTION_TIMEOUT_SECONDS)
        except TimeoutError as exc:
            raise TimeoutError("Notebook action timed out") from exc
        finally:
            if run.pending is pending:
                run.pending = None

    async def reply(
        self,
        body: Any,  # Authenticated JSON request body.
        dispatcher: Any,  # Session-bound kernel dispatcher.
    ) -> None:  # Accepted reply has no secret-bearing return value.
        """Accept exactly one correctly bound reply for an active action."""
        if not isinstance(body, dict):
            raise TypeError("Action reply must be a JSON object")
        run_id = _text(body.get("run_id"), "run_id", 64)
        request_id = _text(body.get("request_id"), "request_id", 64)
        run = self.runs.get(run_id)
        if run is None:
            raise BridgeNotFound("AI prompt run has ended")
        if body.get("session_id") != run.session_id or body.get("prompt_cell_id") != run.prompt_cell_id:
            raise ValueError("Action reply does not match its notebook prompt")
        pending = run.pending
        if pending is None or pending.request_id != request_id:
            raise BridgeNotFound("Notebook action has expired")
        if pending.future.done():
            raise BridgeConflict("Notebook action reply was already accepted")
        if not isinstance(body.get("ok"), bool):
            raise TypeError("Action reply ok must be a boolean")
        allowed = {"run_id", "request_id", "session_id", "prompt_cell_id", "ok"}
        if pending.name in TERMINAL_ACTIONS:
            allowed |= {"chain_id", "step_id", "cell_id", "status", "error"}
            if body["ok"]:
                if body.get("status", "scheduled") != "scheduled":
                    raise ValueError("Successful handoff reply must have scheduled status")
                result = {
                    "chain_id": _text(body.get("chain_id"), "chain_id", 100),
                    "step_id": _text(body.get("step_id"), "step_id", 100),
                    "cell_id": _text(body.get("cell_id"), "cell_id", 200),
                    "status": _text(body.get("status", "scheduled"), "status", 30),
                }
            else:
                result = f"Error: {_text(body.get('error'), 'error', MAX_ERROR_CHARS)}"
        elif body["ok"] and pending.name in ("insert_markdown", "insert_code"):
            allowed.add("cell_id")
            cell_id = _text(body.get("cell_id"), "cell_id", 200)
            cell_type = "Markdown" if pending.name == "insert_markdown" else "unexecuted code"
            result = f"Inserted {cell_type} cell {cell_id} in the live notebook model (not saved to disk)."
        else:
            allowed.add("text")
            result = _text(body.get("text"), "text",
                           MAX_REPLY_CHARS if body["ok"] else MAX_ERROR_CHARS)
            if not body["ok"]:
                result = f"Error: {result}"
        if set(body) - allowed:
            raise ValueError("Unexpected action reply field")
        current_id, current_kernel = await dispatcher.resolve(run.session_id)
        if current_id != run.kernel_id or current_kernel is not run.kernel:
            raise ValueError("Notebook session changed kernels during the prompt")
        if self.runs.get(run_id) is not run or run.pending is not pending:
            raise BridgeNotFound("Notebook action has expired")
        if pending.future.done():
            raise BridgeConflict("Notebook action reply was already accepted")
        pending.future.set_result(result)

    def close(
        self,
        run: PromptRun,  # Prompt run that completed or disconnected.
    ) -> None:  # Registry cleanup.
        """Expire all action IDs and cancel a remaining waiter."""
        if self.runs.pop(run.run_id, None) is not run:
            return
        if run.pending is not None and not run.pending.future.done():
            run.pending.future.cancel()
        run.pending = None
