"""Deterministic model choices for public agent-tool lessons.

Only the model's choices are scripted here. Jupyter Server, the live notebook,
the bound kernel, and the subprocess tools perform the actual work.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re

from aidialog.msg_parts import Completion, Msg, Text, ToolResult, ToolUse

FIRST_SCRIPT = "print(sum([3, 5, 8]))\n"
SECOND_SCRIPT = "values = [3, 5, 8]\nprint(sum(values))\nprint(sum(values) / len(values))\n"
NOTE_FILE = "lesson_note.txt"
NOTE_TEXT = "Agent examples use a disposable server folder.\n"


def _text(message) -> str:
    return "".join(part.text for part in getattr(message, "content", ()) if isinstance(part, Text))


def _current_question(messages) -> str:
    return next((_text(message) for message in reversed(messages)
                 if getattr(message, "role", None) == "user"), "")


def _results(messages) -> list[ToolResult]:
    return [part for message in messages for part in getattr(message, "content", ())
            if isinstance(part, ToolResult)]


def _data(result: ToolResult) -> object:
    raw = result.text
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        try:
            return ast.literal_eval(raw)
        except (TypeError, ValueError, SyntaxError):
            return raw


def _completion(model: str, message: str) -> Completion:
    return Completion(model=model, message=Msg("assistant", [Text(message)]))


def _call(model: str, key: str, index: int, name: str, arguments: dict) -> Completion:
    return Completion(model=model, message=Msg("assistant", [ToolUse(
        id=f"agent-example-{key}-{index}", name=name, arguments=arguments,
    )]))


def _checked_results(results: list[ToolResult]) -> list[object]:
    parsed = [_data(result) for result in results]
    if any(isinstance(value, str) and value.startswith("Error:") for value in parsed):
        raise AssertionError("A public lesson tool failed in the isolated server")
    return parsed


def _final(model: str, key: str, results: list[ToolResult]) -> Completion:
    parsed = _checked_results(results)
    if key == "folders-info":
        assert isinstance(parsed[0], dict) and parsed[0].get("location") == "server"
        assert all(parsed[0]["folders"][name]["status"] == "missing" for name in ("assets", "data"))
    elif key in {"folders-ensure", "folders-repeat"}:
        expected = "created" if key == "folders-ensure" else "exists"
        assert all(value.get("status") == expected for value in parsed)
    elif key in {"folders-data", "folders-read"}:
        assert parsed[-1].get("content") == "value\n2\n4\n6\n"
        assert parsed[-1].get("sha256") == hashlib.sha256(b"value\n2\n4\n6\n").hexdigest()
    elif key == "core-cells":
        assert "read_only_values" in str(parsed[-1]) and "[3, 5, 8]" in str(parsed[-1])
    elif key == "core-files":
        assert NOTE_TEXT.strip() in str(parsed[-1])
    elif key == "core-search":
        assert isinstance(parsed[0], dict)
        assert any(item.get("path") == NOTE_FILE for item in parsed[0]["entries"])
    elif key == "agent-create":
        assert isinstance(parsed[0], dict) and parsed[0].get("sha256") == hashlib.sha256(FIRST_SCRIPT.encode()).hexdigest()
        assert "inserted markdown cell" in str(parsed[-1]).lower()
    elif key == "agent-check":
        assert isinstance(parsed[-1], dict) and parsed[-1].get("sha256") == hashlib.sha256(SECOND_SCRIPT.encode()).hexdigest()
    elif key == "agent-run":
        assert "verified same file" in str(parsed[1])
        assert "Exit code: 0." in str(parsed[-1]) and re.search(r"\b16\b", str(parsed[-1]))
    elif key == "agent-shell":
        assert "Exit code: 0." in str(parsed[-1]) and "isolated shell lesson" in str(parsed[-1])
    elif key == "group-execution":
        assert "Exit code: 0." in str(parsed[-1]) and re.search(r"\b42\b", str(parsed[-1]))
    elif key == "group-custom":
        assert float(parsed[0]) == 13.0 and "add_margin" in str(parsed[-1])
    explanation = {
        "folders-info": "The server reported both sibling folders as missing without creating either directory.",
        "folders-ensure": "The server created the shared assets and data directories inside the selected notebook scope.",
        "folders-repeat": "Both directory calls returned exists. Repeating them preserved the existing directories.",
        "folders-data": "The server created the disposable CSV and read back its exact contents and hash.",
        "folders-read": "Core read the same CSV and hash without a write or subprocess tool.",
        "core-cells": "The live cell source defines read_only_values as [3, 5, 8] when run. Reading its source did not execute it.",
        "core-files": "The notebook folder contains the small lesson note. Its text says this is a disposable server folder.",
        "core-search": "The scoped search found the literal phrase in lesson_note.txt. Search only read saved text; it did not edit files. The result lists all observed matching paths and its truncation flag.",
        "agent-create": "The server created agent_lesson.py without overwriting a file. A separate Markdown note was inserted into the live notebook.",
        "agent-check": "The server read the first script and replaced it only after its observed SHA-256 matched. The revised script prints the sum and mean.",
        "agent-run": "A fresh Python subprocess verified the edited server file by its SHA-256, then ran that same file. This did not use the live notebook namespace.",
        "agent-shell": "A shell subprocess printed its marker and working directory on the kernel machine. That directory is a kernel path; the server-file scope is a separate authorization boundary.",
        "group-inspect": "The offered inspection function returned the imported run_python signature and documentation without running it.",
        "group-execution": "A fresh Python subprocess evaluated 6 * 7 and returned 42 with its exit status.",
        "group-custom": "The custom add_margin call returned 13, and the live-cell alias read the custom function's source.",
    }[key]
    return _completion(model, "Deterministic provider fixture. " + explanation +
                       " Observed tool results: " +
                       " | ".join(str(value)[:700] for value in parsed))


def maybe_complete(model: str, messages: list, tools: list) -> Completion | None:
    """Return a plan for an exact public-lesson question, or None otherwise."""
    question = _current_question(messages)
    if not question:
        return None
    names = {tool["name"] for tool in tools}
    results = _results(messages)

    if question.startswith("Use server_folder_info to report the notebook directory"):
        key = "folders-info"
        assert "server_ensure_directory" not in names and "run_shell" not in names
        sequence = [("server_folder_info", {})]
    elif question.startswith("Use server_ensure_directory to create assets/"):
        key = "folders-ensure"
        sequence = [("server_ensure_directory", {"path": "assets"}),
                    ("server_ensure_directory", {"path": "data"})]
    elif question.startswith("Use server_ensure_directory again for assets/"):
        key = "folders-repeat"
        sequence = [("server_ensure_directory", {"path": "assets"}),
                    ("server_ensure_directory", {"path": "data"})]
    elif question.startswith("Ensure data/ exists. Create data/folder-lesson.csv"):
        key = "folders-data"
        sequence = [("server_ensure_directory", {"path": "data"}),
                    ("server_create_file", {"path": "data/folder-lesson.csv", "content": "value\n2\n4\n6\n"}),
                    ("server_read_file", {"path": "data/folder-lesson.csv"})]
    elif question.startswith("Use server_read_file to read data/folder-lesson.csv"):
        key = "folders-read"
        assert "server_ensure_directory" not in names and "server_create_file" not in names
        sequence = [("server_read_file", {"path": "data/folder-lesson.csv"})]
    elif "List this notebook’s cells and read the source of the code cell with ID `auto-values`" in question:
        key = "core-cells"
        sequence = [("list_cells", {"start": 0, "limit": 20}),
                    ("read_cell", {"cell_id": "auto-values"})]
    elif "List the files available in this notebook’s server folder" in question:
        key = "core-files"
        sequence = [("server_list_files", {}), ("server_read_file", {"path": NOTE_FILE})]
    elif "Search this notebook’s authorized server folder for the literal phrase" in question:
        key = "core-search"
        sequence = [("server_search_files", {"query": "disposable server folder"})]
    elif "Create `agent_lesson.py` in the authorized server folder" in question:
        key = "agent-create"
        sequence = [("server_create_file", {"path": "agent_lesson.py", "content": FIRST_SCRIPT}),
                    ("insert_markdown", {"content": "### Agent lesson script\n\n"
                                            "The disposable `agent_lesson.py` prints a sum."})]
    elif "Read `agent_lesson.py` again and obtain its current content hash" in question:
        key = "agent-check"
        sequence = [("server_read_file", {"path": "agent_lesson.py"})]
        if results:
            read = _data(results[0])
            expected = hashlib.sha256(FIRST_SCRIPT.encode()).hexdigest()
            assert isinstance(read, dict) and read.get("sha256") == expected, "Source hash not observed"
            assert read.get("content") == FIRST_SCRIPT, "Source content not observed"
            sequence.append(("server_replace_file", {"path": "agent_lesson.py",
                                                     "content": SECOND_SCRIPT,
                                                     "expected_sha256": read["sha256"]}))
    elif "Check whether the bound kernel can access the exact server file just edited" in question:
        key = "agent-run"
        sequence = [("server_read_file", {"path": "agent_lesson.py"})]
        if results:
            read = _data(results[0])
            expected = hashlib.sha256(SECOND_SCRIPT.encode()).hexdigest()
            assert isinstance(read, dict) and read.get("sha256") == expected, "Edited server hash not observed"
            probe = ("from pathlib import Path\nimport hashlib\n"
                     f"expected = {read['sha256']!r}\n"
                     "for candidate in (Path('agent_lesson.py'), Path('agent-examples/agent_lesson.py')):\n"
                     "    if candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest() == expected:\n"
                     "        print('verified same file', candidate, expected)\n"
                     "        break\n"
                     "else:\n"
                     "    raise SystemExit('Kernel cannot locate the same hashed server file')\n")
            sequence.append(("run_python", {"code": probe, "cwd": "."}))
        if len(results) > 1:
            probe_result = str(_data(results[1]))
            assert "verified same file" in probe_result and "exit code: 0" in probe_result.lower(), "Kernel path mapping failed"
            execute = ("from pathlib import Path\nimport hashlib\n"
                       f"expected = {hashlib.sha256(SECOND_SCRIPT.encode()).hexdigest()!r}\n"
                       "for candidate in (Path('agent_lesson.py'), Path('agent-examples/agent_lesson.py')):\n"
                       "    if candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest() == expected:\n"
                       "        exec(compile(candidate.read_bytes(), str(candidate), 'exec'))\n"
                       "        break\n"
                       "else:\n"
                       "    raise SystemExit('Verified server file is no longer accessible')\n")
            sequence.append(("run_python", {"code": execute, "cwd": "."}))
    elif "Use the shell subprocess tool to print a short message" in question:
        key = "agent-shell"
        sequence = [("run_shell", {"command": "printf 'isolated shell lesson\\n'; pwd"})]
    elif "Use the offered inspection tools to explain the signature and documentation" in question:
        key = "group-inspect"
        sequence = [("inspect_python", {"name": "run_python"})]
    elif "Use `run_python` to calculate 6 * 7 in a fresh subprocess" in question:
        key = "group-execution"
        sequence = [("run_python", {"code": "print(6 * 7)"})]
    elif "Call `add_margin` with value=10 and margin=3" in question:
        key = "group-custom"
        sequence = [("add_margin", {"value": 10, "margin": 3}),
                    ("inspect_live_cell", {"cell_id": "groups-custom-code"})]
    elif "Call `add_code_cell_and_execute` with `content=" in question:
        key = "handoff-add"
        sequence = [("add_code_cell_and_execute", {"content": "print(sum(scores) / len(scores))"})]
    elif "Call `run_and_prompt` with `cell_id=" in question:
        key = "handoff-run"
        sequence = [("run_and_prompt", {"cell_id": "handoff-existing-code",
                                        "prompt": "What mean did the immediately preceding identified code execution print? Explain using its actual run result."})]
    elif "Call `prompt_and_run` with `prompt=" in question:
        key = "handoff-prompt"
        sequence = [("prompt_and_run", {"prompt": "Create and run one short code cell that prints the maximum of the live scores list. Use add_code_cell_and_execute with the new source; do not only suggest code in prose."})]
    elif "Create and run one short code cell that prints the maximum of the live scores list" in question or (
        "Use add_code_cell_and_execute to add and run code that prints the maximum" in question
    ):
        key = "handoff-child-code"
        sequence = [("add_code_cell_and_execute", {"content": "print(max(scores))"})]
    elif "What mean did the immediately preceding identified code execution print?" in question:
        actual = "\n".join(_text(message) for message in messages if getattr(message, "role", None) == "system")
        assert "mean=4.0" in actual, "Native code result was not supplied to child question"
        return _completion(model, "Deterministic provider fixture. The actual identified code run printed mean=4.0.")
    elif "Explain the actual output from the immediately preceding code execution." in question:
        actual = "\n".join(_text(message) for message in messages if getattr(message, "role", None) == "system")
        assert re.search(r"\b12\b", actual), "Native code result was not supplied to child question"
        return _completion(model, "Deterministic provider fixture. The actual preceding code run printed 12.")
    else:
        return None

    assert all(name in names for name, _ in sequence), f"Missing offered tool for {key}"
    if len(results) < len(sequence):
        if results:
            _checked_results(results)
        name, arguments = sequence[len(results)]
        return _call(model, key, len(results), name, arguments)
    return _final(model, key, results)
