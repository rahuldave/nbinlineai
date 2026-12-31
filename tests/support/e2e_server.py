"""Start an isolated JupyterLab for browser tests with a deterministic provider.

This file is only used by the test command. It does not alter application settings
or the user's running JupyterLab server.
"""

from __future__ import annotations

import ast
import asyncio
import base64
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from aidialog.msg_parts import Completion, InputImage, Msg, Text, ToolResult, ToolUse


async def fake_complete(
    backend: str,
    model: str,
    messages: list,
    tools: list,
    reasoning_effort: str | None = None,
) -> Completion:
    """Echo supplied context, with controlled tool, error, and cancel branches."""
    from tests.support.agent_examples_provider import maybe_complete

    example = maybe_complete(model, messages, tools)
    if example is not None:
        return example
    latest = "".join(
        part.text for part in getattr(messages[-1], "content", []) if isinstance(part, Text)
    )
    current_user = next((
        "".join(part.text for part in getattr(message, "content", []) if isinstance(part, Text))
        for message in reversed(messages) if getattr(message, "role", None) == "user"
    ), "")
    transcript = "\n".join(
        str(getattr(part, "text", ""))
        for message in messages
        for part in getattr(message, "content", [])
        if isinstance(part, (Text, ToolResult))
    )
    schema_names = [tool["name"] for tool in tools]
    system_text = "".join(
        part.text for part in getattr(messages[0], "content", []) if isinstance(part, Text)
    )
    if "E2E_AUTO_" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if results:
            return Completion(model=model, message=Msg("assistant", [Text(
                "AUTO_COMPLETE " + transcript[-10000:]
            )]))
        if "E2E_AUTO_NONE" in current_user:
            assert not schema_names
            return Completion(model=model, message=Msg("assistant", [Text("AUTO_NONE_NO_TOOLS")]))
        if "E2E_AUTO_EXPLICIT" in current_user:
            assert schema_names == ["run_python"]
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="auto-explicit", name="run_python", arguments={"code": "print('EXPLICIT_RESULT', 42)"}
            )]))
        core = {"list_cells", "read_cell", "server_folder_info", "server_list_files", "server_search_files", "server_read_file"}
        assert core <= set(schema_names), schema_names
        if "E2E_AUTO_CORE" in current_user:
            assert {"server_ensure_directory", "server_create_file", "server_replace_file", "run_shell", "run_python", "replace_cell"}.isdisjoint(schema_names)
            plan = [
                ("server_list_files", {}),
                ("server_search_files", {"query": "AUTO_FILE_MARKER"}),
                ("server_read_file", {"path": "fixture.txt"}),
                ("notebook_reader" if "E2E_AUTO_CORE_ALIAS" in current_user else "read_cell",
                 {"cell_id": "core-target"}),
            ]
        else:
            assert {"server_ensure_directory", "server_create_file", "server_replace_file", "run_python", "run_shell", "replace_cell"} <= set(schema_names)
            folder = re.search(r"folder=([a-z0-9-]+)", current_user).group(1)
            cwd = str(Path(os.environ["NBINLINEAI_E2E_SERVER_ROOT"]) / folder)
            before = "print('AUTO_SCRIPT_RESULT', 41)\n"
            after = "print('AUTO_SCRIPT_RESULT', 42)\n"
            digest = hashlib.sha256(after.encode()).hexdigest()
            plan = [
                ("server_create_file", {"path": "agent-script.py", "content": before}),
                ("server_replace_file", {"path": "agent-script.py", "content": after,
                    "expected_sha256": hashlib.sha256(before.encode()).hexdigest()}),
                ("replace_cell", {"cell_id": "agent-target", "expected_source": "agent_value = 1",
                    "new_source": "agent_value = 2"}),
                ("insert_markdown", {"content": "AUTO_INSERTED_NOTE"}),
                ("run_python", {"cwd": cwd, "code": "from pathlib import Path; import hashlib, runpy; "
                    + f"assert hashlib.sha256(Path('agent-script.py').read_bytes()).hexdigest() == {digest!r}; "
                    + "runpy.run_path('agent-script.py')"}),
                ("run_shell", {"cwd": cwd, "command": "echo AUTO_SHELL_RESULT"}),
            ]
        return Completion(model=model, message=Msg("assistant", [
            ToolUse(id=f"auto-{i}", name=name, arguments=arguments)
            for i, (name, arguments) in enumerate(plan)
        ]))

    # Exercise the shipped lesson's natural questions through real notebook tools.
    # Only the model's choice of calls is deterministic; tools still read and
    # mutate the isolated kernel's files and originating live notebook.
    starter_question = next((name for name, phrase in {
        "create": "Use the starter tools to begin the shade walk report.",
        "edit": "The first takeaway sounds too certain for three readings.",
        "saved": "Quote the bench B note and report the ID.",
        "live": "Quote the note's current text, including `UNSAVED_SHADE_NOTE`",
        "insert": "add a concise `### Shade walk summary` note",
    }.items() if phrase in current_user), None)
    if starter_question:
        from nbinlineai.tools import TOOL_GROUPS

        assert set(schema_names) == set(TOOL_GROUPS["starter"])
        assert "$`field_study`" not in current_user
        assert "'root': 'starter_field_study'" in current_user
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        root = "starter_field_study"
        report = f"{root}/report.md"
        source = f"{root}/observations.csv"
        saved = f"{root}/field_log.ipynb"
        original = "The shaded benches were cooler in this small sample."
        revised = ("In these three observations, more shade coincided with lower temperature; "
                   "this does not show cause.")
        draft = (
            "import csv\n\n"
            f"with open({source!r}, encoding='utf-8', newline='') as stream:\n"
            "    for row in csv.DictReader(stream):\n"
            "        print(f\"Bench {row['bench']}: {row['shade_minutes']} min shade, "
            "{row['temperature_c']} C.\")\n"
        )
        report_match = re.search(r"```markdown\n(.*?)\n```", current_user, re.DOTALL)
        if starter_question == "create":
            assert report_match is not None
        sequences = {
            "create": [("list_files", {"path": root}), ("view_file", {"path": source}),
                       ("create_file", {"path": report, "contents":
                           report_match.group(1) + "\n" if report_match else ""})],
            "edit": [("view_file", {"path": report}),
                     ("file_str_replace", {"path": report, "old_str": original,
                                           "new_str": revised, "expected_matches": 1}),
                     ("view_file", {"path": report})],
            "saved": [("list_notebooks", {"path": root}),
                      ("find_notebook_cells", {"path": saved, "query": "STUDY_ANCHOR_SHADE"}),
                      ("read_notebook_cell", {"path": saved, "cell_id": "field-log-observation"})],
            "live": [("list_cells", {"start": 0, "limit": 50}),
                     ("read_cell", {"cell_id": "starter-live-scratch"})],
            "insert": [("view_file", {"path": report}),
                       ("insert_markdown", {"content": "### Shade walk summary\n\n"
                            "Bench A: 31 C. Bench B: 28 C. Bench C: 27 C.\n\n" + revised}),
                       ("insert_code", {"content": draft})],
        }
        sequence = sequences[starter_question]
        if len(results) < len(sequence):
            name, arguments = sequence[len(results)]
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id=f"starter-{starter_question}-{len(results)}", name=name, arguments=arguments,
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "Starter lesson tool results:\n\n" + "\n\n".join(result.text for result in results)
        )]))
    if "E2E_MEDIA_NATIVE_IMAGE" in current_user:
        # Observe the provider-entry message, not a tool result or a rendered preview.
        parts = getattr(messages[-1], "content", [])
        images = [part for part in parts if isinstance(part, InputImage)]
        assert all(not isinstance(part, InputImage)
                   for message in messages[:-1]
                   for part in getattr(message, "content", []))
        assert len(images) <= 1
        assert all("data:image/" not in part.text for message in messages
                   for part in getattr(message, "content", [])
                   if isinstance(part, (Text, ToolResult)))
        if not images:
            report = "NATIVE_IMAGE count=0"
        else:
            uri = images[0].text
            assert uri.startswith("data:image/png;base64,")
            encoded = uri.removeprefix("data:image/png;base64,")
            assert len(encoded) <= 8_000_000
            raw = base64.b64decode(encoded, validate=True)
            assert raw.startswith(b"\x89PNG\r\n\x1a\n")
            report = (f"NATIVE_IMAGE count=1 mime=image/png bytes={len(raw)} "
                      f"sha256={hashlib.sha256(raw).hexdigest()}")
        return Completion(model=model, message=Msg("assistant", [Text(report)]))
    if "E2E_CATALOG_LIST_CELLS" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="catalog-list-cells", name="list_cells", arguments={"start": 0, "limit": 20}
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(results[-1].text)]))
    if "E2E_MEDIA_CAPABILITIES" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="media-capabilities", name="browser_capabilities", arguments={}
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "MEDIA_CAPABILITIES " + results[-1].text[:3000]
        )]))
    if "E2E_MEDIA_SAVE_DESCRIPTOR" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            match = re.search(r"sha256=([0-9a-f]{64})", current_user)
            if not match:
                raise ValueError("E2E media test needs an exact source hash")
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="media-save-descriptor", name="save_media",
                arguments={"media": {"path": "source.png", "sha256": match.group(1)},
                           "save_to": "auto"}
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "SAVED_MEDIA_DESCRIPTOR " + results[-1].text[:3000]
        )]))
    if "E2E_CAPTURE_TOOL_DESCRIPTOR" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="capture-tool-descriptor", name="capture_tool",
                arguments={"timeout": 15, "source_id": "", "save_to": None, "max_size": 1280}
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "CAPTURE_TOOL_DESCRIPTOR " + results[-1].text[:3000]
        )]))
    if "E2E_HANDOFF_PROMPT_RUN_NO_CHOICE" in current_user:
        return Completion(model=model, message=Msg("assistant", [ToolUse(
            id="handoff-no-choice", name="prompt_and_run",
            arguments={"prompt": "E2E_HANDOFF_P1_NO_CHOICE Explain this notebook."},
        )]))
    if "E2E_HANDOFF_PROMPT_RUN_NESTED" in current_user:
        return Completion(model=model, message=Msg("assistant", [ToolUse(
            id="handoff-nested-p0", name="prompt_and_run",
            arguments={"prompt": "E2E_HANDOFF_P1_NESTED Choose code now."},
        )]))
    if "E2E_HANDOFF_P1_NESTED" in current_user:
        return Completion(model=model, message=Msg("assistant", [ToolUse(
            id="handoff-nested-p1", name="prompt_and_run",
            arguments={"prompt": "E2E_HANDOFF_P2_SHOULD_NOT_EXIST"},
        )]))
    if "E2E_HANDOFF_P1_NO_CHOICE" in current_user:
        return Completion(model=model, message=Msg("assistant", [Text("No code was selected.")]))
    if "E2E_HANDOFF_RUN_PROMPT_EXISTING" in current_user:
        return Completion(model=model, message=Msg("assistant", [ToolUse(
            id="handoff-existing-result", name="run_and_prompt",
            arguments={"cell_id": "target", "prompt": "E2E_HANDOFF_RESULT_PROMPT Explain the existing cell output."},
        )]))
    handoff_cases = {
        "E2E_HANDOFF_ADD": ("add_code_cell_and_execute", {
            "content": "handoff_value = 41\nprint('HANDOFF_ADD_RESULT', handoff_value)",
        }),
        "E2E_HANDOFF_EXISTING": ("add_code_cell_and_execute", {"cell_id": "target"}),
        "E2E_HANDOFF_RUN_PROMPT": ("run_and_prompt", {
            "content": "handoff_value = 42\nprint('HANDOFF_RESULT', handoff_value)",
            "prompt": "E2E_HANDOFF_RESULT_PROMPT Explain the exact prior output.",
        }),
        "E2E_HANDOFF_PROMPT_RUN": ("prompt_and_run", {
            "prompt": "E2E_HANDOFF_P1_SELECT Create and execute one code cell.",
        }),
        "E2E_HANDOFF_P1_SELECT": ("add_code_cell_and_execute", {
            "content": "handoff_value = 43\nprint('HANDOFF_P1_RESULT', handoff_value)",
        }),
    }
    for marker, (name, arguments) in handoff_cases.items():
        if marker in current_user:
            if name not in schema_names:
                return Completion(model=model, message=Msg("assistant", [Text(f"MISSING_HANDOFF_SCHEMA {name}")]))
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id=f"handoff-{marker}", name=name, arguments=arguments,
            )]))
    if "E2E_HANDOFF_RESULT_PROMPT" in current_user:
        return Completion(model=model, message=Msg("assistant", [Text(
            "HANDOFF_P1_RECEIVED " + system_text[-1200:]
        )]))
    cell_edit_sequences = {
        "E2E_CELL_EDIT_SOURCE": [
            ("find_cells", {"query": "UNSAVED_MARKER", "cell_type": "code"}),
            ("replace_cell", {"cell_id": "target", "expected_source": "UNSAVED_MARKER = 10",
                              "new_source": "UNSAVED_MARKER = 11"}),
            ("replace_cell", {"cell_id": "target", "expected_source": "UNSAVED_MARKER = 10",
                              "new_source": "UNSAVED_MARKER = 11"}),
            ("replace_cell", {"cell_id": "ask", "expected_source": "E2E_CELL_EDIT_SOURCE",
                              "new_source": "wrong"}),
        ],
        "E2E_CELL_EDIT_STRUCTURE": [
            ("split_cell", {"cell_id": "a", "line": 2, "expected_source": "alpha\nbeta"}),
            ("merge_cells", {"first_cell_id": "b", "second_cell_id": "c",
                             "expected_first": "bravo", "expected_second": "charlie"}),
            ("copy_cell", {"cell_id": "b", "after_cell_id": "d"}),
            ("move_cell", {"cell_id": "d", "after_cell_id": "a"}),
            ("delete_cell", {"cell_id": "e", "expected_source": "erase me"}),
        ],
        "E2E_CELL_EDIT_LINES": [
            ("cell_insert_line", {"cell_id": "target", "line": 2, "content": "middle",
                                  "expected_source": "first\nlast"}),
            ("cell_replace_lines", {"cell_id": "target", "start_line": 2, "end_line": 2,
                                    "content": "replaced", "expected_source": "first\nmiddle\nlast"}),
            ("cell_str_replace", {"cell_id": "target", "old_str": "last", "new_str": "tail",
                                  "expected_matches": 1}),
        ],
    }
    for marker, sequence in cell_edit_sequences.items():
        if marker not in current_user:
            continue
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if len(results) < len(sequence):
            name, arguments = sequence[len(results)]
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id=f"cell-edit-{len(results)}", name=name, arguments=arguments)]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "CELL_EDIT_DONE " + "\n".join(part.text for part in results)[:3500])]))
    if "E2E_FASTCORE_TOOLS" in current_user:
        required = {"show_doc", "file_str_replace", "view_file"}
        if not required.issubset(schema_names):
            return Completion(model=model, message=Msg("assistant", [Text(
                "MISSING_FASTCORE_SCHEMAS " + ",".join(sorted(required.difference(schema_names)))
            )]))
        results = [
            part for message in messages for part in getattr(message, "content", [])
            if isinstance(part, ToolResult)
        ]
        calls = (
            ("show_doc", {"name": "lesson_rate"}),
            ("file_str_replace", {"path": "fastcore-fixture.txt", "old_str": "Original", "new_str": "Revised"}),
            ("view_file", {"path": "fastcore-fixture.txt", "start_line": 1, "end_line": 2}),
        )
        if len(results) < len(calls):
            name, arguments = calls[len(results)]
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id=f"e2e-fastcore-{len(results)}", name=name, arguments=arguments,
            )]))

        def result_text(part: ToolResult) -> str:
            """Unquote the kernel dispatcher's repr of a returned string."""
            try:
                value = ast.literal_eval(part.text)
            except (SyntaxError, ValueError):
                return part.text
            return value if isinstance(value, str) else part.text

        return Completion(model=model, message=Msg("assistant", [Text(
            "Live function documentation:\n\n" + result_text(results[0])
            + "\n\nEdited file contents:\n\n" + result_text(results[2])
        )]))
    if "E2E_AI_AUDIT" in current_user:
        markers = (
            "EARLIER_AI_QUESTION", "EARLIER_AI_ANSWER",
            "LATER_AI_QUESTION", "LATER_AI_ANSWER", "OWN_MOVED_ANSWER",
        )
        locations = []
        for marker in markers:
            roles = [
                str(message.role) for message in messages
                if marker in "".join(
                    part.text for part in getattr(message, "content", [])
                    if isinstance(part, Text)
                )
            ]
            locations.append(f"{marker}={','.join(roles) or 'absent'}")
        return Completion(model=model, message=Msg("assistant", [Text("; ".join(locations))]))
    if "E2E_INHERIT_INSPECT" in current_user:
        details = (
            f"INHERITED_SCHEMAS={','.join(schema_names)}; "
            f"OLD_SOURCE={'OLD_SOURCE_SHOULD_TRIM' in system_text}; "
            f"NEAR_SOURCE={'NEAREST_SOURCE_INCLUDED' in system_text}; "
            f"ANSWER_ONLY_SOURCE={'ANSWER_ONLY_DECLARATION' in system_text}; "
            f"CODE_ONLY_SOURCE={'CODE_ONLY_DECLARATION' in system_text}; "
            f"CURRENT_QUESTION={current_user}"
        )
        return Completion(model=model, message=Msg("assistant", [Text(details)]))
    if ("E2E_INHERIT_CALL_BUMP" in current_user
            or "E2E_INHERIT_CALL_ALIAS" in current_user
            or "Use the available `record_bonus` function exactly once" in current_user):
        name = ("record_bonus" if "record_bonus" in current_user else
                "bump_alias" if "E2E_INHERIT_CALL_ALIAS" in current_user else "bump")
        if name not in schema_names:
            return Completion(model=model, message=Msg("assistant", [Text(f"MISSING_DECLARED_SCHEMA {name}")]))
        results = [
            part for message in messages for part in getattr(message, "content", [])
            if isinstance(part, ToolResult)
        ]
        if not results:
            arguments = {"points": 4} if name == "record_bonus" else {"value": 4}
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-inherited-call", name=name, arguments=arguments,
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"The declared {name} function ran in this notebook's Python kernel. Result: {results[-1].text}"
        )]))
    if "E2E_ERROR" in transcript:
        raise RuntimeError("E2E synthetic provider failure")
    if "E2E_PENDING_ANSWER" in current_user:
        await asyncio.sleep(4)
    if "E2E_SLOW" in transcript:
        await asyncio.sleep(30)
    if "E2E_LEARNING_FIRST" in latest:
        return Completion(model=model, message=Msg("assistant", [Text("E2E_FIRST_TUTOR_REPLY")]))
    if "E2E_EDIT_FIRST" in latest:
        return Completion(model=model, message=Msg("assistant", [Text("ORIGINAL_HISTORY_ANSWER")]))
    if "E2E_CODE_BLOCK" in latest:
        return Completion(
            model=model,
            message=Msg("assistant", [Text("Example:\n\n```python\nvalue = 2 + 2\nprint(value)\n```")]),
        )
    if "Add a short study note about live notebook context" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="docs-live-note", name="insert_markdown",
                arguments={"content": "### Live notebook note\n\nThis editable note was added after the AI answer. Save the notebook when it is ready."},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "I added an editable Markdown note below this answer. You can revise it before saving."
        )]))
    if "Add the public study page as a notebook note" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="docs-web-note", name="url_to_note",
                arguments={"url": "https://example.org/study-lesson"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            "I added a source-attributed study note below this answer. Review the source before using it."
        )]))
    if "E2E_BRIDGE_READ" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-live-read", name="read_cell",
                arguments={"cell_id": "live-later", "start_line": 1, "end_line": 2},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"Live notebook read: {results[-1].text}"
        )]))
    if "E2E_BRIDGE_INSERT" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            if "E2E_BRIDGE_DELAY" in current_user:
                await asyncio.sleep(3)
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-live-insert", name="insert_markdown",
                arguments={"content": "E2E_INSERTED_NOTE in the originating notebook"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"Notebook action result: {results[-1].text}"
        )]))
    if "E2E_BRIDGE_CODE" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-live-code", name="insert_code",
                arguments={"content": "new_code_ran = True\nprint('NEW_CODE_EXECUTED')"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"An editable code cell was inserted without running it. {results[-1].text}"
        )]))
    if "E2E_BRIDGE_MISSING" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-live-missing", name="read_cell",
                arguments={"cell_id": "missing-cell"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"Notebook action result: {results[-1].text}"
        )]))
    if "E2E_WEB_NOTE" in current_user:
        results = [part for message in messages for part in getattr(message, "content", [])
                   if isinstance(part, ToolResult)]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-web-note", name="url_to_note",
                arguments={"url": "https://example.org/study-lesson"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"Web note result: {results[-1].text}"
        )]))
    if "search_kernel_names" in current_user and "study_roster_marker" in current_user:
        if "search_kernel_names" not in schema_names:
            return Completion(model=model, message=Msg("assistant", [Text(
                "MISSING_DECLARED_SCHEMA search_kernel_names"
            )]))
        results = [
            part for message in messages
            for part in getattr(message, "content", [])
            if isinstance(part, ToolResult)
        ]
        if not results:
            return Completion(model=model, message=Msg("assistant", [ToolUse(
                id="e2e-bundled-search", name="search_kernel_names",
                arguments={"query": "study_roster_marker"},
            )]))
        return Completion(model=model, message=Msg("assistant", [Text(
            f"The built-in found this live Python name: {results[-1].text}"
        )]))
    if "What does this average tell us?" in latest:
        return Completion(
            model=model,
            message=Msg("assistant", [Text("The average score is 8. It summarizes the three scores with one number, while the individual values still show how much they vary.")]),
        )
    if "Show a short Python example for checking the average." in latest:
        return Completion(
            model=model,
            message=Msg("assistant", [Text("You can verify it with:\n\n```python\nscores = [6, 8, 10]\nprint(sum(scores) / len(scores))\n```")]),
        )
    if "How should I begin checking the average?" in latest:
        return Completion(
            model=model,
            message=Msg("assistant", [Text("What two pieces do you need to calculate a mean? Try finding the total first, then count how many scores you have.")]),
        )
    if "I found the total. What comes next?" in latest:
        return Completion(
            model=model,
            message=Msg("assistant", [Text("Nice start. How many scores are in your list, and what happens when you divide the total by that count?")]),
        )
    if "Use add_bonus to update the score" in transcript:
        results = [
            part for message in messages
            for part in getattr(message, "content", [])
            if isinstance(part, ToolResult)
        ]
        if not results:
            return Completion(
                model=model,
                message=Msg("assistant", [ToolUse(id="docs-call-1", name=tools[0]["name"], arguments={"value": 4})]),
            )
        return Completion(model=model, message=Msg("assistant", [Text("The updated score is 14. The notebook's Python function made that change in the live kernel.")]))
    if "E2E_TOOL" in current_user:
        results = [
            part for message in messages
            for part in getattr(message, "content", [])
            if isinstance(part, ToolResult)
        ]
        if not results:
            tool_name = tools[0]["name"]
            return Completion(
                model=model,
                message=Msg("assistant", [ToolUse(id="e2e-call-1", name=tool_name,
                                                  arguments={"value": 4})]),
            )
    text = f"E2E provider={backend} model={model} effort={reasoning_effort or 'default'}\n\n{transcript[-4000:]}"
    return Completion(model=model, message=Msg("assistant", [Text(text)]))


class FakeSubscriptionRuntime:
    """Offline account and round adapter for opt-in subscription browser tests."""

    def __init__(self) -> None:
        self.connected = True

    async def status(self) -> dict:
        return {
            "state": "connected" if self.connected else "signed_out",
            "configured": self.connected,
            "auth_mode": "chatgpt" if self.connected else None,
            "account": {"display_name": "E2E student"} if self.connected else None,
            "models": [{"id": "gpt-6-sol", "display_name": "GPT 6 Sol",
                        "efforts": ["medium", "high"], "default_effort": "medium"}],
            "usage": await self.usage(),
        }

    async def usage(self) -> dict:
        return {"state": "unavailable"}

    async def start_login(self, method: str) -> dict:
        self.connected = False
        if method == "browser":
            return {"login_id": "e2e-login", "state": "connecting",
                    "auth_url": "https://example.test/auth"}
        return {"login_id": "e2e-login", "state": "connecting",
                "device_code": "E2E-CODE", "verification_url": "https://example.test/device"}

    async def cancel_login(self, login_id: str) -> None:
        self.connected = False

    async def disconnect(self) -> None:
        self.connected = False

    async def close(self) -> None:
        self.connected = False

    async def cancel(self, run_id: str) -> None:
        # The request task itself is cancelled by the host. No account-global
        # state changes, so another notebook's run remains independent.
        return None

    def round_wire_cost(self, messages: list, tools: list) -> int:
        from nbinlineai.context_budget import json_chars, messages_chars

        return json_chars(tools) + messages_chars(messages)

    async def complete_round(
        self, model: str, messages: list, tools: list, *, reasoning_effort: str | None,
        scope: dict, run_id: str,
    ) -> Completion:
        if not self.connected:
            raise RuntimeError("E2E ChatGPT account is disconnected")
        latest = "".join(
            part.text for part in getattr(messages[-1], "content", []) if isinstance(part, Text)
        )
        if "E2E_SUBSCRIPTION_SCOPE" in latest:
            answer = f"E2E ChatGPT scope={scope['access']} working={Path(scope['working_folder']).name}"
            return Completion(model=model, message=Msg("assistant", [Text(answer)]))
        return await fake_complete("openai_codex_subscription", model, messages, tools,
                                   reasoning_effort=reasoning_effort)


def main() -> None:
    port = int(os.environ.get("NBINLINEAI_E2E_PORT", "8897"))
    if port == 8888:
        raise SystemExit("E2E tests refuse port 8888")
    if not 1 <= port <= 65535:
        raise SystemExit("E2E port must be between 1 and 65535")
    with tempfile.TemporaryDirectory(prefix="nbinlineai-e2e-") as tmp:
        base = Path(tmp)
        for name in ("root", "config", "runtime", "data", "xdg", "ipython"):
            (base / name).mkdir()
        # Disposable notebook copies use this exact Jupyter server root to
        # answer the public setup prompt in their isolated test kernels.
        os.environ["NBINLINEAI_E2E_SERVER_ROOT"] = str(base / "root")
        kernelspec = base / "data" / "kernels" / "python3"
        kernelspec.mkdir(parents=True)
        (kernelspec / "kernel.json").write_text(json.dumps({
            "argv": [sys.executable, "-m", "ipykernel_launcher",
                     "-f", "{connection_file}"],
            "display_name": "Python 3 (ipykernel)" if os.environ.get("NBINLINEAI_DOCS_CAPTURE") == "1" else "Python 3 (nbinlineai E2E)",
            "language": "python",
        }))
        os.environ["JUPYTER_CONFIG_DIR"] = str(base / "config")
        os.environ["JUPYTER_RUNTIME_DIR"] = str(base / "runtime")
        os.environ["JUPYTER_DATA_DIR"] = str(base / "data")
        os.environ["XDG_CONFIG_HOME"] = str(base / "xdg")
        os.environ["IPYTHONDIR"] = str(base / "ipython")
        os.environ["NBINLINEAI_E2E_MEDIA_FIXTURE"] = "1"
        live = os.environ.get("NBINLINEAI_E2E_LIVE") == "1"
        if not live:
            # Blank overrides prevent the test server from reading a developer's
            # real .env. Browser tests configure isolated fake keys through the UI.
            os.environ["OPENAI_API_KEY"] = ""
            os.environ["ANTHROPIC_API_KEY"] = ""
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from nbinlineai import providers

        observer_file = os.environ.get("NBINLINEAI_WORKED_NATIVE_IMAGE_OBSERVER_FILE")
        if observer_file:
            if not live:
                raise SystemExit("Native image observation requires the owned live E2E server")
            from scripts.worked_native_image_observer import install

            install(Path(observer_file))

        if not live:
            providers.complete = fake_complete
            if os.environ.get("NBINLINEAI_E2E_SUBSCRIPTION") == "1":
                from nbinlineai import subscription_runtime

                fake_subscription = FakeSubscriptionRuntime()
                subscription_runtime.get_subscription_runtime = lambda: fake_subscription
            # Keep browser coverage deterministic and offline; production URL
            # validation and fetching are exercised in dedicated Python tests.
            import importlib

            prompt_module = importlib.import_module("nbinlineai.prompt")
            prompt_module.fetch_url_markdown = lambda url: (
                f"Source: {url}\n\n### Study lesson\n\nCompare each claim with its supporting evidence before drawing a conclusion."
            )
        from jupyterlab.labapp import main as lab_main

        sys.argv = [
            "jupyter-lab",
            f"--ServerApp.port={port}",
            "--ServerApp.port_retries=0",
            f"--ServerApp.root_dir={base / 'root'}",
            "--ServerApp.open_browser=False",
            "--ServerApp.token=",
            "--ServerApp.password=",
            "--ServerApp.allow_remote_access=False",
            "--ServerApp.ip=127.0.0.1",
        ]
        lab_main()


if __name__ == "__main__":
    main()
