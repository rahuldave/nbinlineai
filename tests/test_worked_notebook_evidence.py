"""The worked-evidence gate must not mistake prose or an initial receipt for success."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts.check_worked_evidence import (
    _handoff_effect,
    _later_effect,
    _literal_insert_names,
    _observed_resume_transition,
    execution_deferral_summary,
    validate_examples,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _code(cell_id: str, source: str, *, executed: bool = True, metadata: dict | None = None) -> dict:
    return {"cell_type": "code", "id": cell_id, "source": source,
            "metadata": metadata or {}, "execution_count": 1 if executed else None,
            "outputs": [{"output_type": "stream", "name": "stdout", "text": "ok\n"}] if executed else []}


def _markdown(cell_id: str, source: str, metadata: dict | None = None) -> dict:
    return {"cell_type": "markdown", "id": cell_id, "source": source,
            "metadata": metadata or {}}


def _fixture(tmp_path: Path, *, state: str = "completed", later: bool = False) -> Path:
    rows = {
        "example_tool": {
            "normal_example": {"notebook": "example.ipynb", "cell_id": "normal", "mode": "python"},
            "ai_example": {"notebook": "example.ipynb", "cell_id": "question"},
        }
    }
    cells = [
        _code("normal", "print(example_tool())", metadata={"nbinlineaiWorkedDirectCalls": [
            {"name": "example_tool", "cellId": "normal", "completed": True},
        ]}),
        _markdown("question", "Use &`example_tool` and report its result.",
                  {"nbinlineai": {"isPromptCell": True, "promptMode": "compact"}}),
        _markdown("answer", "The operation was requested.",
                  {"nbinlineai": {"isOutputCell": True, "promptCellId": "question",
                                  "status": "done"}}),
        _markdown("trace", "Observed call", {"nbinlineaiWorkedEvidence": {
            "questionCellId": "question", "observedTools": [{
                "name": "example_tool", "resultState": state, "frontendAction": True,
                "operationId": "op-1",
            }],
        }}),
    ]
    if later:
        cells.extend([
            _markdown("status-question", "Use &`operation_status` on op-1.",
                      {"nbinlineai": {"isPromptCell": True, "promptMode": "compact"}}),
            _markdown("status-answer", "It completed.",
                      {"nbinlineai": {"isOutputCell": True, "promptCellId": "status-question",
                                      "status": "done"}}),
            _markdown("status-trace", "Observed status", {"nbinlineaiWorkedEvidence": {
                "questionCellId": "status-question", "observedTools": [{
                    "name": "operation_status", "resultState": "completed", "frontendAction": True,
                    "targetOperationId": "op-1", "operationState": "completed",
                }],
            }}),
        ])
    for helper in ("insert_tools", "insert_tool_catalog", "tool_catalog", "tools_markdown"):
        rows[helper] = {
            "normal_example": {"notebook": "example.ipynb", "cell_id": helper, "mode": "python"},
            "ai_example": None, "ai_exception_reason": "This is a setup helper.",
        }
        cells.append(_code(helper, f"print({helper}())"))
    (tmp_path / "tool-coverage.json").write_text(json.dumps(rows), encoding="utf-8")
    (tmp_path / "example.ipynb").write_text(json.dumps({"cells": cells}), encoding="utf-8")
    return tmp_path


def _check(path: Path, *, strict: bool = True) -> list[str]:
    return validate_examples(path, require_executed=strict, public_tools={"example_tool"})


def test_execution_handoff_requires_real_native_target_and_matching_source() -> None:
    source = "print('native result')"
    code = _code("native-target", source)
    receipt = {
        "name": "add_code_cell_and_execute", "status": "scheduled",
        "cellId": "native-target", "codeCellId": "native-target",
        "chainId": "chain-1", "stepId": "step-1",
        "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
        "executionCount": 1,
    }
    assert _handoff_effect([code], "add_code_cell_and_execute", receipt)
    assert not _handoff_effect([code], "add_code_cell_and_execute",
                               receipt | {"codeCellId": "missing-target"})
    assert not _handoff_effect([code], "add_code_cell_and_execute",
                               receipt | {"sourceSha256": "wrong-digest"})
    assert not _handoff_effect([code], "add_code_cell_and_execute",
                               receipt | {"status": "requested"})
    assert not _handoff_effect([code], "add_code_cell_and_execute",
                               receipt | {"executionCount": 2})
    code["outputs"] = [{"output_type": "error", "ename": "RuntimeError", "evalue": "failed"}]
    assert not _handoff_effect([code], "add_code_cell_and_execute", receipt)


def test_prompt_handoff_requires_completed_child_and_nested_native_choice() -> None:
    source = "print(6)"
    code = _code("native-target", source)
    child = _markdown("child", "Run code", {"nbinlineai": {"isPromptCell": True}})
    answer = _markdown("answer", "Scheduled.", {
        "nbinlineai": {"isOutputCell": True, "promptCellId": "child", "status": "done"}
    })
    trace = _markdown("trace", "Observed", {"nbinlineaiWorkedEvidence": {
        "questionCellId": "child", "observedTools": [{
            "name": "add_code_cell_and_execute", "chainId": "chain-1",
            "cellId": "native-target", "resultState": "scheduled",
        }]
    }})
    receipt = {
        "name": "prompt_and_run", "status": "scheduled", "cellId": "child",
        "chainId": "chain-1", "stepId": "step-1", "codeCellId": "native-target",
        "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
        "executionCount": 1, "childQuestionId": "child",
    }
    assert _handoff_effect([code, child, answer, trace], "prompt_and_run", receipt)
    assert not _handoff_effect([code, child, trace], "prompt_and_run", receipt)
    trace["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"][0]["chainId"] = "other-chain"
    assert not _handoff_effect([code, child, answer, trace], "prompt_and_run", receipt)


def test_handoff_receipt_kind_rejects_unexecuted_target_in_full_gate(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    coverage_file = path / "tool-coverage.json"
    coverage = json.loads(coverage_file.read_text())
    entry = coverage.pop("example_tool")
    entry.update(receipt_kind="execution_handoff", receipt_variable="receipt",
                 receipt_inspect_cell="inspect")
    coverage["add_code_cell_and_execute"] = entry
    coverage_file.write_text(json.dumps(coverage))
    notebook_file = path / "example.ipynb"
    book = json.loads(notebook_file.read_text())
    cells = book["cells"]
    cells[0]["source"] = "receipt = add_code_cell_and_execute(content=\"print('native')\")"
    cells[0]["metadata"]["nbinlineaiWorkedDirectCalls"][0]["name"] = "add_code_cell_and_execute"
    cells[1]["source"] = "Use &" + chr(96) + "add_code_cell_and_execute" + chr(96) + "."
    source = "print('native')"
    receipt = {
        "name": "add_code_cell_and_execute", "status": "scheduled",
        "cellId": "native-target", "codeCellId": "native-target",
        "chainId": "chain-1", "stepId": "step-1",
        "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
        "executionCount": 1,
    }
    cells[3]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"] = [
        receipt | {"resultState": "scheduled"}
    ]
    cells.extend([
        _code("native-target", source),
        _code("inspect", "print(receipt.status)", metadata={
            "nbinlineaiWorkedHandoff": receipt | {"variable": "receipt"}
        }),
    ])
    notebook_file.write_text(json.dumps(book))
    assert validate_examples(path, require_executed=True,
                             public_tools={"add_code_cell_and_execute"}) == []
    cells[-1]["metadata"]["nbinlineaiWorkedHandoff"]["sourceSha256"] = "wrong"
    notebook_file.write_text(json.dumps(book))
    assert "handoff receipt lacks matching native execution proof" in "\n".join(
        validate_examples(path, require_executed=True,
                          public_tools={"add_code_cell_and_execute"})
    )
    cells[-1]["metadata"]["nbinlineaiWorkedHandoff"]["sourceSha256"] = receipt["sourceSha256"]
    cells[-2]["execution_count"] = None
    notebook_file.write_text(json.dumps(book))
    assert "no completed result or linked later operation effect" in "\n".join(
        validate_examples(path, require_executed=True,
                          public_tools={"add_code_cell_and_execute"})
    )


@pytest.mark.parametrize("name", ["start_camera", "capture_camera", "record_camera"])
def test_camera_calls_require_direct_execution(tmp_path: Path, name: str) -> None:
    examples = _fixture(tmp_path)
    coverage_path = examples / "tool-coverage.json"
    rows = json.loads(coverage_path.read_text(encoding="utf-8"))
    rows[name] = rows.pop("example_tool")
    coverage_path.write_text(json.dumps(rows), encoding="utf-8")
    notebook_path = examples / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook_path.write_text(json.dumps(notebook).replace("example_tool", name), encoding="utf-8")
    assert validate_examples(examples, require_executed=True, public_tools={name}) == []
    assert execution_deferral_summary(examples) == "0 execution deferrals"

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][0]["execution_count"] = None
    notebook["cells"][0]["metadata"]["nbinlineaiWorkedDirectCalls"] = []
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "normal Python call was not executed" in "\n".join(
        validate_examples(examples, require_executed=True, public_tools={name})
    )


def test_execution_deferral_is_rejected_for_any_tool(tmp_path: Path) -> None:
    examples = _fixture(tmp_path)
    coverage_path = examples / "tool-coverage.json"
    rows = json.loads(coverage_path.read_text(encoding="utf-8"))
    rows["example_tool"]["execution_deferral"] = {"modes": ["normal"]}
    coverage_path.write_text(json.dumps(rows), encoding="utf-8")
    assert "execution deferrals are no longer accepted" in "\n".join(
        validate_examples(examples, require_executed=True, public_tools={"example_tool"})
    )
    assert execution_deferral_summary(examples) == "1 execution deferrals"


def test_completed_live_call_and_normal_python_execution_are_required(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    assert _check(path) == []
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][0]["execution_count"] = None
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "normal Python call was not executed" in "\n".join(_check(path))


def test_dead_code_and_unrelated_stdout_are_not_direct_call_evidence(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][0]["source"] = "if False:\n    example_tool()\nprint('unrelated')"
    notebook["cells"][0]["metadata"]["nbinlineaiWorkedDirectCalls"] = []
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path, strict=False) == []  # Source offers an executable example.
    assert "lacks observed direct execution" in "\n".join(_check(path))


def test_observed_assignment_does_not_need_a_display_output(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][0]["source"] = "saved = example_tool()"
    notebook["cells"][0]["outputs"] = []
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path) == []


def test_answer_prose_does_not_substitute_for_observed_call(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][3]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"] = []
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "no observed live call" in "\n".join(_check(path))


def test_receipt_requires_matching_later_terminal_observation(tmp_path: Path) -> None:
    path = _fixture(tmp_path, state="receipt accepted")
    assert "no completed result or linked later operation effect" in "\n".join(_check(path))
    path = _fixture(tmp_path, state="receipt accepted", later=True)
    assert _check(path) == []
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][6]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"][0][
        "targetOperationId"] = "different-operation"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "no completed result or linked later operation effect" in "\n".join(_check(path))


@pytest.mark.parametrize("control, expected", [
    ("pause_recording", "paused"),
    ("resume_recording", "running"),
    ("cancel_operation", "cancelled"),
])
def test_control_effect_needs_a_successful_exact_later_status_lookup(
    control: str, expected: str,
) -> None:
    target = "TargetOperation0123456789abcdef01234"
    control_id = "ControlOperation0123456789abcdef0123"
    call = {"name": control, "operationId": control_id, "targetOperationId": target}
    lookup = {"name": "operation_status", "resultState": "completed",
              "targetOperationId": target, "operationState": expected}
    cells = [
        _markdown("control-question", f"Use &`{control}`.",
                  {"nbinlineai": {"isPromptCell": True}}),
        _markdown("control-answer", "Requested.",
                  {"nbinlineai": {"isOutputCell": True, "promptCellId": "control-question",
                                  "status": "done"}}),
        _markdown("status-question", "Check the same operation.",
                  {"nbinlineai": {"isPromptCell": True}}),
        _markdown("status-answer", "Checked.",
                  {"nbinlineai": {"isOutputCell": True, "promptCellId": "status-question",
                                  "status": "done"}}),
        _markdown("status-trace", "Observed lookup", {"nbinlineaiWorkedEvidence": {
            "questionCellId": "status-question", "observedTools": [lookup],
        }}),
    ]
    assert _later_effect(cells, 0, call)
    for change in (
        {"resultState": "failed"}, {"resultState": "receipt accepted"},
        {"targetOperationId": "DifferentOperation0123456789abcdef01"},
        {"operationState": "completed" if expected != "completed" else "running"},
    ):
        cells[-1]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"] = [lookup | change]
        assert not _later_effect(cells, 0, call), change
    cells[-1]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"] = [lookup]
    cells[3]["metadata"]["nbinlineai"]["status"] = "failed"
    assert not _later_effect(cells, 0, call)


def test_resume_accepts_exact_saved_media_row_transition_after_paused_status() -> None:
    target = "TargetOperation0123456789abcdef01234"
    call = {"name": "resume_recording", "resultState": "receipt accepted",
            "operationId": "ControlOperation0123456789abcdef0123", "targetOperationId": target}
    question_id = "resume-question"
    action = {"name": "resume_recording", "questionCellId": question_id,
              "targetOperationId": target, "observedBefore": "paused",
              "observedAfter": "running", "completed": True}
    cells = [
        _markdown("paused-question", "Check recording status.",
                  {"nbinlineai": {"isPromptCell": True}}),
        _markdown("paused-answer", "Paused.",
                  {"nbinlineai": {"isOutputCell": True, "promptCellId": "paused-question",
                                  "status": "done"}}),
        _markdown("paused-trace", "Observed paused status", {"nbinlineaiWorkedEvidence": {
            "questionCellId": "paused-question", "observedTools": [{
                "name": "operation_status", "resultState": "completed",
                "targetOperationId": target, "operationState": "paused",
            }],
        }}),
        _markdown(question_id, "Use resume_recording.",
                  {"nbinlineai": {"isPromptCell": True}}),
        _markdown("resume-answer", "Control receipt accepted.",
                  {"nbinlineai": {"isOutputCell": True, "promptCellId": question_id,
                                  "status": "done"}}),
        _markdown("resume-observation", "The Media row changed from paused to running.",
                  {"nbinlineaiWorkedUIActions": [action]}),
    ]
    assert _observed_resume_transition(cells, 3, question_id, call)
    for change in (
        {"resultState": "failed"}, {"operationId": None},
        {"targetOperationId": "different-target"},
    ):
        assert not _observed_resume_transition(cells, 3, question_id, call | change)
    for change in (
        {"questionCellId": "different-question"}, {"targetOperationId": "different-target"},
        {"observedBefore": "running"}, {"observedAfter": "completed"},
        {"completed": False},
    ):
        cells[-1]["metadata"]["nbinlineaiWorkedUIActions"] = [action | change]
        assert not _observed_resume_transition(cells, 3, question_id, call)
    cells[-1]["metadata"]["nbinlineaiWorkedUIActions"] = [action]
    cells[2]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"][0][
        "operationState"] = "running"
    assert not _observed_resume_transition(cells, 3, question_id, call)


def test_failed_result_and_missing_answer_are_not_saved_evidence(tmp_path: Path) -> None:
    path = _fixture(tmp_path, state="failed")
    assert "no completed result or linked later operation effect" in "\n".join(_check(path))
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][2]["metadata"] = {}
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "expected one completed, nonempty linked saved answer" in "\n".join(_check(path))


def test_completed_label_cannot_mask_a_pending_operation_state(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    call = notebook["cells"][3]["metadata"]["nbinlineaiWorkedEvidence"]["observedTools"][0]
    call["operationState"] = "running"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "no completed result or linked later operation effect" in "\n".join(_check(path))


def test_failed_answer_does_not_count_as_completed_evidence(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"][2]["metadata"]["nbinlineai"]["status"] = "failed"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "expected one completed, nonempty linked saved answer" in "\n".join(_check(path))


def test_receipt_inspection_needs_kernel_recorded_terminal_state(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    rows = json.loads((path / "tool-coverage.json").read_text(encoding="utf-8"))
    rows["example_tool"].update(receipt_inspect_cell="inspect", receipt_variable="received")
    (path / "tool-coverage.json").write_text(json.dumps(rows), encoding="utf-8")
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"].insert(1, _code("inspect", "print(received.status)", metadata={
        "nbinlineaiWorkedReceipts": [{"variable": "received", "operationId": "op-1",
                                        "status": "running"}],
    }))
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "no verified terminal result" in "\n".join(_check(path))
    notebook["cells"][1]["metadata"]["nbinlineaiWorkedReceipts"][0]["status"] = "completed"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path) == []


def test_manual_comparison_is_structural_not_fake_python_execution(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    rows = json.loads((path / "tool-coverage.json").read_text(encoding="utf-8"))
    rows["example_tool"]["normal_example"] = {
        "notebook": "example.ipynb", "cell_id": "manual", "mode": "jupyterlab",
    }
    (path / "tool-coverage.json").write_text(json.dumps(rows), encoding="utf-8")
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    notebook["cells"].insert(0, _markdown("manual", "For a manual comparison, use the "
        "JupyterLab editor to perform the same example_tool action on a disposable copy."))
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path, strict=False) == []
    assert "lacks a visible observed outcome" in "\n".join(_check(path))
    notebook["cells"][0]["source"] += "\nObserved in JupyterLab: found the selected cell."
    notebook["cells"][0]["metadata"]["nbinlineaiWorkedUIActions"] = [{
        "name": "example_tool", "completed": True,
        "observedBefore": "Selected cell was available.",
        "observedAfter": "found the selected cell.",
    }]
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path) == []


def test_insert_tools_requires_later_receipt_and_actual_declaration(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    coverage_path = path / "tool-coverage.json"
    rows = json.loads(coverage_path.read_text(encoding="utf-8"))
    rows["insert_tools"].update({
        "receipt_variable": "receipt",
        "receipt_inspect_cell": "insert-inspect",
        "receipt_kind": "insert_tools",
        "receipt_success_status": "inserted",
        "receipt_cell_id_required": True,
    })
    coverage_path.write_text(json.dumps(rows), encoding="utf-8")
    notebook_path = path / "example.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    helper_index = next(i for i, cell in enumerate(notebook["cells"])
                        if cell["id"] == "insert_tools")
    notebook["cells"][helper_index]["source"] = "receipt = insert_tools(['example_tool'])\nprint(receipt)"
    notebook["cells"].insert(helper_index + 1, _markdown("declaration", "&`example_tool`"))
    notebook["cells"].extend([
        _code("insert-inspect", "print(receipt.status, receipt.cell_id)", metadata={
            "nbinlineaiWorkedInsertion": {
                "variable": "receipt", "status": "requested", "insertedCellId": "declaration",
                "declarations": ["example_tool"], "cellPresent": True,
            },
        }),
    ])
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "no verified inserted result" in "\n".join(_check(path))

    notebook["cells"][-1]["metadata"]["nbinlineaiWorkedInsertion"]["status"] = "inserted"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert _check(path) == []

    notebook["cells"][helper_index + 1]["source"] = "A different declaration"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "inserted declaration cell does not match receipt" in "\n".join(_check(path))

    notebook["cells"][helper_index + 1]["source"] = "&`other_tool`"
    insertion = notebook["cells"][-1]["metadata"]["nbinlineaiWorkedInsertion"]
    insertion["declarations"] = ["other_tool"]
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "inserted declaration cell does not match receipt" in "\n".join(_check(path))

    insertion["declarations"] = ["example_tool"]
    notebook["cells"][helper_index + 1]["source"] = "&`example_tool` and &`other_tool`"
    notebook_path.write_text(json.dumps(notebook), encoding="utf-8")
    assert "inserted declaration cell does not match receipt" in "\n".join(_check(path))


def test_scoped_execution_still_checks_all_source_mappings(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    rows = json.loads((path / "tool-coverage.json").read_text(encoding="utf-8"))
    rows["insert_tools"]["normal_example"]["notebook"] = "other.ipynb"
    (path / "tool-coverage.json").write_text(json.dumps(rows), encoding="utf-8")
    (path / "other.ipynb").write_text(json.dumps({"cells": [
        _code("insert_tools", "print(insert_tools())", executed=False),
    ]}), encoding="utf-8")

    assert validate_examples(path, require_executed=True,
                             public_tools={"example_tool"},
                             only_notebook="example.ipynb") == []
    assert "normal Python call was not executed" in "\n".join(
        validate_examples(path, require_executed=True,
                          public_tools={"example_tool"})
    )
    assert "normal Python call was not executed" in "\n".join(
        validate_examples(path, require_executed=True,
                          public_tools={"example_tool"},
                          only_notebook="other.ipynb")
    )

    (path / "other.ipynb").write_text(json.dumps({"cells": [
        _code("wrong-cell", "print(insert_tools())", executed=False),
    ]}), encoding="utf-8")
    assert "insert_tools: expected exactly one cell" in "\n".join(
        validate_examples(path, require_executed=True,
                          public_tools={"example_tool"},
                          only_notebook="example.ipynb")
    )


def test_scoped_execution_rejects_unknown_or_unsafe_notebook(tmp_path: Path) -> None:
    path = _fixture(tmp_path)
    for notebook in ("missing.ipynb", "../example.ipynb"):
        assert validate_examples(path, require_executed=True,
                                 public_tools={"example_tool"},
                                 only_notebook=notebook)


def test_published_examples_have_saved_real_execution_evidence() -> None:
    """The published catalog needs observed evidence for every nondeferred mode."""
    errors = validate_examples(PROJECT_ROOT / "examples", require_executed=True)
    summary = execution_deferral_summary(PROJECT_ROOT / "examples")
    assert not errors, summary + "\n" + "\n".join(errors)


@pytest.mark.parametrize("source,group", [
    ("insert_tool_catalog()", "starter"),
    ('insert_tool_catalog("code")', "code"),
    ('insert_tool_catalog(group="web")', "web"),
])
def test_catalog_insertion_evidence_resolves_literal_group(source, group):
    from nbinlineai.tools import TOOL_GROUPS
    assert _literal_insert_names(source) == set(TOOL_GROUPS[group])


@pytest.mark.parametrize("source", [
    'insert_tool_catalog("missing")',
    "insert_tool_catalog(group=selected)",
    "insert_tool_catalog([])",
])
def test_catalog_insertion_evidence_rejects_unknown_or_dynamic_group(source):
    with pytest.raises(ValueError, match="group"):
        _literal_insert_names(source)
