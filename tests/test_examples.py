"""Keep student notebooks valid and runnable without a provider key."""

import ast
import asyncio
import hashlib
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import nbformat
import pytest
from jupyter_client import AsyncKernelManager
from PIL import Image as PILImage

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = [
    "notebook-folders.ipynb",
    "automatic-tools.ipynb",
    "tool-groups.ipynb",
    "notebook-execution-handoffs.ipynb",
    "context-selection.ipynb",
    "quickstart.ipynb",
    "live-variables-and-tools.ipynb",
    "socratic-learning-dialog.ipynb",
    "bundled-tools.ipynb",
    "live-notebook-tools.ipynb",
    "python-and-web-tools.ipynb",
    "fastcore-tools.ipynb",
    "project-tools.ipynb",
    "tool-catalog-inspection.ipynb",
    "tool-catalog-files.ipynb",
    "tool-catalog-saved-notebooks.ipynb",
    "tool-catalog-live-notebook.ipynb",
    "tool-catalog-web.ipynb",
    "tool-catalog-processes.ipynb",
    "browser-media-foundation.ipynb",
    "browser-media-outputs.ipynb",
    "browser-media-capture.ipynb",
    "browser-media-playback.ipynb",
    "browser-media-transforms.ipynb",
    "browser-media-integration.ipynb",
    "browser-media-attachment.ipynb",
    "jupyter-ai-and-nbinlineai.ipynb",
    "codex-acp-worked-example.ipynb",
    "data/ecosystem-lesson.ipynb",
]
SERVER_ROOT_EXAMPLES = {
    "browser-media-foundation.ipynb", "browser-media-outputs.ipynb",
    "browser-media-playback.ipynb", "browser-media-transforms.ipynb",
    "browser-media-integration.ipynb", "browser-media-attachment.ipynb",
}


def test_capture_receipt_helper_redacts_identifiers_on_rerun(capsys: pytest.CaptureFixture[str]) -> None:
    notebook = json.loads((ROOT / "examples" / "browser-media-capture.ipynb").read_text())
    setup = next(cell for cell in notebook["cells"] if cell["id"] == "capture-setup")
    source = "".join(setup["source"])
    functions = [node for node in ast.parse(source).body
                 if isinstance(node, ast.FunctionDef)
                 and node.name in {"public_media_result", "show_media_receipt"}]
    namespace = {"PILImage": PILImage}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "capture-setup", "exec"), namespace)  # noqa: S102
    result = {
        "source_id": "private-source-123", "width": 640,
        "nested": [{"deviceId": "private-device-456", "group_id": "private-group-789",
                    "label": "private-room-name", "media": b"private-pixels"}],
    }
    receipt = SimpleNamespace(status="completed", error=None, result=result)
    namespace["show_media_receipt"]("start_camera", receipt)
    displayed = capsys.readouterr().out
    assert "start_camera completed None" in displayed
    assert "'width': 640" in displayed
    assert displayed.count("[withheld]") == 4
    assert "[14 media bytes withheld]" in displayed
    for private in ("private-source-123", "private-device-456", "private-group-789",
                    "private-room-name", "private-pixels"):
        assert private not in displayed
    assert result["source_id"] == "private-source-123"


TOOL_REFERENCE = re.compile(r"&`([A-Za-z_][A-Za-z0-9_]*)`")
# These two cells need a live JupyterLab execution-bound comm; the second also
# depends on the inserted-cell receipt from the first.
CATALOG_UI_CELLS = {
    ("live-variables-and-tools.ipynb", "live-insert-catalog-call"),
    ("live-variables-and-tools.ipynb", "live-insert-catalog-inspect"),
}
HEADLESS_UI_CELLS = {
    ("tool-groups.ipynb", "groups-inspect-insert"): 'insert_tool_catalog(group="inspect")',
    ("tool-groups.ipynb", "groups-inspect-receipt"): 'inspection_receipt.status',
    ("tool-groups.ipynb", "groups-execution-insert"): 'insert_tools(group="execution")',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-request"):
        'add_code_cell_and_execute(content=',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-inspect"): 'receipt.status',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-run-request"): 'run_and_prompt(',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-run-inspect"): 'run_receipt.status',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-prompt-request"): 'prompt_and_run(',
    ("notebook-execution-handoffs.ipynb", "handoff-direct-prompt-inspect"): 'prompt_receipt.status',
    ("live-variables-and-tools.ipynb", "live-insert-tools-optional"):
        "insert_tools(",
    ("live-variables-and-tools.ipynb", "live-insert-tools-inspect"):
        "receipt.status",
    ("live-variables-and-tools.ipynb", "live-insert-catalog-call"):
        'from nbinlineai.tools import *\n\ncatalog_receipt = insert_tool_catalog(group="code")\n'
        'catalog_receipt\n',
    ("live-variables-and-tools.ipynb", "live-insert-catalog-inspect"):
        'print(catalog_receipt.status, catalog_receipt.cell_id, catalog_receipt.error)\n'
        'assert catalog_receipt.status == "inserted", "Wait for the note, then rerun this cell."\n'
        'assert catalog_receipt.cell_id\n',
    ("browser-media-foundation.ipynb", "media-capabilities-call"): "browser_capabilities(",
    ("browser-media-foundation.ipynb", "media-capabilities-inspect"): "capabilities.status",
    ("browser-media-foundation.ipynb", "media-save-call"): "save_media(",
    ("browser-media-foundation.ipynb", "media-save-inspect"): "saved.status",
    ("browser-media-foundation.ipynb", "media-status-call"): "operation_status(",
    ("browser-media-foundation.ipynb", "media-status-inspect"): "lookup.status",
    ("browser-media-foundation.ipynb", "media-cancel-call"): "cancel_operation(",
    ("browser-media-foundation.ipynb", "media-cancel-inspect"): "cancelled.status",
    ("browser-media-foundation.ipynb", "media-release-call"): "release_media(",
    ("browser-media-foundation.ipynb", "media-release-inspect"): "released.status",
    ("browser-media-foundation.ipynb", "media-cleanup"): "saved.media",
    ("browser-media-outputs.ipynb", "view-call"): "read_notebook_view(",
    ("browser-media-outputs.ipynb", "view-inspect"): "view.status",
    ("browser-media-outputs.ipynb", "selection-call"): "read_selection(",
    ("browser-media-outputs.ipynb", "selection-inspect"): "selection.status",
    ("browser-media-outputs.ipynb", "selection-nonempty-call"): "read_selection(",
    ("browser-media-outputs.ipynb", "selection-nonempty-inspect"): "selected_text.status",
    ("browser-media-outputs.ipynb", "outputs-list-call"): "list_outputs(",
    ("browser-media-outputs.ipynb", "outputs-list-inspect"): "raster_listing.result",
    ("browser-media-outputs.ipynb", "output-read-call"): "read_output(",
    ("browser-media-outputs.ipynb", "output-read-inspect"): "text_read.status",
    ("browser-media-outputs.ipynb", "output-export-call"): "export_output(",
    ("browser-media-outputs.ipynb", "output-export-inspect"): "raster_export.status",
    ("browser-media-outputs.ipynb", "data-list-call"): "list_outputs(",
    ("browser-media-outputs.ipynb", "data-list-inspect"): "data_listing.status",
    ("browser-media-outputs.ipynb", "data-export-call"): "export_output(",
    ("browser-media-outputs.ipynb", "data-export-inspect"): "data_export.status",
    ("browser-media-outputs.ipynb", "canvas-list-call"): "list_canvases(",
    ("browser-media-outputs.ipynb", "canvas-output-list-call"): "list_outputs(",
    ("browser-media-outputs.ipynb", "canvas-output-list-inspect"): "canvas_listing.result",
    ("browser-media-outputs.ipynb", "canvas-list-inspect"): "canvases.status",
    ("browser-media-outputs.ipynb", "canvas-capture-call"): "capture_canvas(",
    ("browser-media-outputs.ipynb", "canvas-capture-inspect"): "canvas_still.status",
    ("browser-media-outputs.ipynb", "canvas-export-call"): "export_canvas(",
    ("browser-media-outputs.ipynb", "canvas-export-inspect"): "canvas_saved.status",
    ("browser-media-outputs.ipynb", "canvas-start-call"): "start_canvas(",
    ("browser-media-outputs.ipynb", "canvas-start-inspect"): "canvas_source.status",
    ("browser-media-outputs.ipynb", "region-call"): "capture_notebook_region(",
    ("browser-media-outputs.ipynb", "region-inspect"): "region.status",
    ("browser-media-outputs.ipynb", "outputs-cleanup"): "release_media(",
    ("browser-media-outputs.ipynb", "source-stop-inspect"): "stopped_source.status",
    ("browser-media-playback.ipynb", "playback-choose-call"): "choose_file(",
    ("browser-media-playback.ipynb", "playback-choose-inspect"): "selected.status",
    ("browser-media-playback.ipynb", "playback-open-call"): "open_media(",
    ("browser-media-playback.ipynb", "playback-open-inspect"): "opened.status",
    ("browser-media-playback.ipynb", "playback-play-call"): "play_media(",
    ("browser-media-playback.ipynb", "playback-play-inspect"): "playing.status",
    ("browser-media-playback.ipynb", "playback-pause-call"): "pause_media(",
    ("browser-media-playback.ipynb", "playback-pause-inspect"): "paused.status",
    ("browser-media-playback.ipynb", "playback-seek-call"): "seek_media(",
    ("browser-media-playback.ipynb", "playback-seek-inspect"): "seeked.status",
    ("browser-media-playback.ipynb", "playback-volume-call"): "set_media_volume(",
    ("browser-media-playback.ipynb", "playback-volume-inspect"): "volume.status",
    ("browser-media-playback.ipynb", "playback-close-call"): "close_media(",
    ("browser-media-playback.ipynb", "playback-close-inspect"): "closed.status",
    ("browser-media-playback.ipynb", "playback-copy-call"): "copy_text(",
    ("browser-media-playback.ipynb", "playback-copy-inspect"): "copied.status",
    ("browser-media-playback.ipynb", "playback-paste-call"): "paste_content(",
    ("browser-media-playback.ipynb", "playback-paste-inspect"): "pasted.status",
    ("browser-media-transforms.ipynb", "transform-frames-call"): "extract_frames(",
    ("browser-media-transforms.ipynb", "transform-frames-inspect"): "frames.status",
    ("browser-media-transforms.ipynb", "transform-crop-call"): "crop_image(",
    ("browser-media-transforms.ipynb", "transform-crop-inspect"): "crop.status",
    ("browser-media-transforms.ipynb", "transform-annotate-call"): "annotate_image(",
    ("browser-media-transforms.ipynb", "transform-annotate-inspect"): "annotated.status",
    ("browser-media-integration.ipynb", "integration-list-call"): "list_outputs(",
    ("browser-media-integration.ipynb", "integration-list-inspect"): "listing.status",
    ("browser-media-integration.ipynb", "integration-export-call"): "export_output(",
    ("browser-media-integration.ipynb", "integration-export-inspect"): "exported.status",
    ("browser-media-integration.ipynb", "integration-preview-call"): "open_media(",
    ("browser-media-integration.ipynb", "integration-preview-inspect"): "preview.status",
    ("browser-media-integration.ipynb", "integration-crop-call"): "crop_image(",
    ("browser-media-integration.ipynb", "integration-crop-inspect"): "crop.status",
    ("browser-media-integration.ipynb", "integration-save-call"): "save_media(",
    ("browser-media-integration.ipynb", "integration-save-inspect"): "saved.status",
    ("browser-media-integration.ipynb", "integration-attach-call"): "attach_media(",
    ("browser-media-integration.ipynb", "integration-attach-inspect"): "attached.status",
    ("browser-media-integration.ipynb", "integration-close-call"): "close_media(",
    ("browser-media-integration.ipynb", "integration-close-inspect"): "closed_preview.status",
    ("browser-media-integration.ipynb", "integration-file-cleanup"): "saved_path.unlink()",
    ("browser-media-attachment.ipynb", "attachment-call"): "attach_media(",
    ("browser-media-attachment.ipynb", "attachment-inspect"): "attached.status",
    ("browser-media-attachment.ipynb", "attachment-cleanup"): "source_path.unlink()",
    ("browser-media-capture.ipynb", "canvas-recorder-output"): "display(HTML(",
    ("browser-media-capture.ipynb", "canvas-recorder-list-outputs"): "list_outputs(",
    ("browser-media-capture.ipynb", "canvas-recorder-list-canvases"): "list_canvases(",
    ("browser-media-capture.ipynb", "canvas-recorder-start-canvas"): "start_canvas(",
    ("browser-media-capture.ipynb", "canvas-recorder-source-id"): "canvas_source.result",
    ("browser-media-capture.ipynb", "canvas-recorder-stop-source-direct"): "stop_source(",
    ("browser-media-capture.ipynb", "capture-fresh-cleanup-call"): "start_camera(",
    ("browser-media-capture.ipynb", "capture-fresh-cleanup-inspect"): "fresh_cleanup_camera.status",
}
CAPTURE_DEMO_VARIABLES = {
    "list_media_sources": "devices", "start_camera": "camera",
    "capture_camera": "still", "start_recording": "recording",
    "pause_recording": "paused", "resume_recording": "resumed",
    "stop_recording": "stopped_recording", "stop_source": "stopped_microphone",
    "start_microphone": "microphone", "read_audio_levels": "levels",
    "record_camera": "camera_clip", "record_microphone": "microphone_clip",
    "setup_share": "sharing_controls", "start_share": "sharing",
    "capture_screen": "screenshot", "capture_tool": "alias_frame",
    "stop_share": "stopped_share",
}
for name, variable in CAPTURE_DEMO_VARIABLES.items():
    HEADLESS_UI_CELLS[("browser-media-capture.ipynb", f"capture-{name}-call")] = f"{name}("
    HEADLESS_UI_CELLS[("browser-media-capture.ipynb", f"capture-{name}-inspect")] = f", {variable})"
HEADLESS_UI_CELLS[("browser-media-capture.ipynb", "capture-cleanup")] = "stop_source(camera_id)"
HEADLESS_UI_CELLS[("browser-media-capture.ipynb", "capture-cleanup-inspect")] = ", camera_cleanup)"


async def _run_code(
    kernel: AsyncKernelManager,  # isolated Python kernel for one example
    source: str,  # one ordinary code cell's source
) -> str:
    """Execute one ordinary cell and return its visible text output."""
    client = kernel.client()
    client.start_channels()
    try:
        await client.wait_for_ready(timeout=15)
        message_id = client.execute(source)
        output: list[str] = []
        while True:
            message = await client.get_iopub_msg(timeout=15)
            if message.get("parent_header", {}).get("msg_id") != message_id:
                continue
            kind = message.get("msg_type")
            content = message.get("content", {})
            if kind == "error":
                raise AssertionError(f"Example code failed: {content.get('evalue')}")
            if kind == "stream":
                output.append(content.get("text", ""))
            if kind in ("execute_result", "display_data"):
                output.append(content.get("data", {}).get("text/plain", ""))
            if kind == "status" and content.get("execution_state") == "idle":
                return "".join(output)
    finally:
        client.stop_channels()


@pytest.mark.parametrize("relative_path", EXAMPLES)
def test_shipped_example_code_cells_run_headlessly(relative_path: str) -> None:  # relative_path: example notebook
    """Run setup code; skip only exact JupyterLab receipt or helper cells."""
    notebook_path = ROOT / "examples" / relative_path
    notebook = json.loads(notebook_path.read_text())
    nbformat.validate(notebook)
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert code_cells, f"No code cells in {relative_path}"
    saved = [cell for cell in code_cells if cell.get("outputs")]
    if saved:
        assert all(cell.get("execution_count") is not None for cell in saved)
        displayed = json.dumps([cell["outputs"] for cell in saved])
        assert not re.search(r"Bearer\s+\S+|sk-[A-Za-z0-9_-]{20,}|/Users/|"
                             r"/(?:private/)?var/folders/|/tmp/nbinlineai-", displayed)

    async def run(kernel_cwd: Path) -> tuple[list[str], list[str]]:
        """Execute setup in notebook order and inspect every AI question's offered names."""
        kernel = AsyncKernelManager(kernel_name="python3")
        await kernel.start_kernel(cwd=str(kernel_cwd))
        try:
            if relative_path in SERVER_ROOT_EXAMPLES:
                # This isolated kernel owns a nested folder below the explicit
                # server root. Answer only its published setup prompt; run the
                # rest of the notebook source without changing it.
                server_root = kernel_cwd.parents[2]
                assert kernel_cwd.relative_to(server_root).parts[:2] == ("workspace", "examples")
                await _run_code(
                    kernel,
                    f"input = lambda prompt='': {str(server_root)!r}",
                )
            outputs: list[str] = []
            unresolved: list[str] = []
            declared: set[str] = set()
            for cell in notebook["cells"]:
                source = "".join(cell["source"])
                if cell["cell_type"] == "code":
                    tags = set(cell.get("metadata", {}).get("tags", []))
                    if "nbinlineai-ui-only" in tags:
                        assert (relative_path, cell["id"]) in HEADLESS_UI_CELLS
                    if (relative_path, cell["id"]) in HEADLESS_UI_CELLS:
                        assert "nbinlineai-ui-only" in tags
                        assert HEADLESS_UI_CELLS[(relative_path, cell["id"])] in source
                        if (relative_path, cell["id"]) in CATALOG_UI_CELLS:
                            assert source == HEADLESS_UI_CELLS[(relative_path, cell["id"])]
                    else:
                        outputs.append(await _run_code(kernel, source))
                    continue
                if cell["cell_type"] != "markdown":
                    continue
                ai = cell.get("metadata", {}).get("nbinlineai", {})
                if ai.get("promptCellId") or ai.get("isOutputCell"):
                    continue
                current = set(TOOL_REFERENCE.findall(source))
                if not ai.get("isPromptCell"):
                    declared.update(current)
                    continue
                names = sorted(declared | current)
                if names:
                    probe = (
                        "import builtins\n"
                        f"print([name for name in {names!r} "
                        "if name not in get_ipython().user_ns and not hasattr(builtins, name)])"
                    )
                    missing = ast.literal_eval((await _run_code(kernel, probe)).strip())
                    unresolved.extend(f"{cell['id']}: {name}" for name in missing)
                declared.update(current)
            return outputs, unresolved
        finally:
            await kernel.shutdown_kernel(now=True)

    with TemporaryDirectory(prefix="nbinlineai-example-") as scratch:
        kernel_cwd = ROOT
        if relative_path in SERVER_ROOT_EXAMPLES:
            kernel_cwd = Path(scratch) / "workspace" / "examples" / "run"
            kernel_cwd.mkdir(parents=True)
        if relative_path == "browser-media-transforms.ipynb":
            clip_name = "owned-notebook-tab-2087303b97be.webm"
            clip = ROOT / "examples" / "media" / clip_name
            assert clip.stat().st_size == 72134
            assert hashlib.sha256(clip.read_bytes()).hexdigest() == (
                "2087303b97be4ba56da4d95d19d1106f6c0ddb5d9030e3f74f5c47e84bc4d63a"
            )
            local_media = kernel_cwd / "media"
            local_media.mkdir()
            shutil.copyfile(clip, local_media / clip_name)
        outputs, unresolved = asyncio.run(run(kernel_cwd))
    assert not unresolved, f"Unbound inherited tool references in {relative_path}: {unresolved}"
    if relative_path == "bundled-tools.ipynb":
        assert "&`find_notebook_cells`" in "\n".join(outputs)
        assert "&`read_notebook_cell`" in "\n".join(outputs)
        assert "&`search_kernel_names`" in "\n".join(outputs)
    if relative_path == "live-variables-and-tools.ipynb":
        assert "&`record_bonus`" in "\n".join(outputs)
        assert "Tool calls observed: 0" in "\n".join(outputs)
    if relative_path == "live-notebook-tools.ipynb":
        assert "&`list_cells`" in "\n".join(outputs)
        assert "&`insert_markdown`" in "\n".join(outputs)
    if relative_path == "python-and-web-tools.ipynb":
        assert "&`inspect_python`" in "\n".join(outputs)
        assert "&`average_alias`" in "\n".join(outputs)
    if relative_path == "fastcore-tools.ipynb":
        text = "\n".join(outputs)
        assert "Number of observed visits" in text
        assert "Visits in the first observation" in text
        assert "Serialize" in text
        assert "Status: planned" in text
    if relative_path == "project-tools.ipynb":
        text = "\n".join(outputs)
        assert "Disposable project ready" in text
        assert "stable-note" in text
        assert "visits" in text
        assert "Study notes" in text
    if relative_path == "tool-catalog-inspection.ipynb":
        text = "\n".join(outputs)
        assert "catalog_double" in text
        assert "Path.read_text" in text
    if relative_path == "tool-catalog-files.ipynb":
        text = "\n".join(outputs)
        assert "Disposable folder:" in text
        assert "Counts" in text
        assert "sha256:" in text
    if relative_path == "tool-catalog-saved-notebooks.ipynb":
        assert "catalog-note" in "\n".join(outputs)
    if relative_path == "tool-catalog-live-notebook.ipynb":
        assert "Live notebook tools imported" in "\n".join(outputs)
    if relative_path == "tool-catalog-web.ipynb":
        assert "Source: https://docs.python.org/3/tutorial/datastructures.html" in "\n".join(outputs)
    if relative_path == "tool-catalog-processes.ipynb":
        text = "\n".join(outputs)
        assert "catalog-ready" in text
        assert "5" in text
    if relative_path == "browser-media-foundation.ipynb":
        text = "\n".join(outputs)
        assert "sha256" in text
        assert "workspace/examples/run/browser-media-source-" in text
    if relative_path == "browser-media-transforms.ipynb":
        text = "\n".join(outputs)
        assert "Disposable source and derivative files removed" in text
        assert "Exact created PNG and recorded notebook-tab clip" in text
        assert "workspace/examples/run/nbinlineai-transform-" in text
    if relative_path == "browser-media-integration.ipynb":
        assert "Disposable 8x8 output image ready; no file saved." in "\n".join(outputs)
    if relative_path == "jupyter-ai-and-nbinlineai.ipynb":
        assert "meadow: 5.50 visits per ten flowers" in "\n".join(outputs)
        assert "courtyard: 2.29 visits per ten flowers" in "\n".join(outputs)
    if relative_path == "codex-acp-worked-example.ipynb":
        diagnostics = "\n".join(outputs)
        assert "Needs work:" in diagnostics
        assert "North count: expected 3, got 2" in diagnostics
        assert "South count: expected 3, got 2" in diagnostics
        assert "regions: expected ['East', 'North', 'South'], got ['North', 'South']" in diagnostics
        assert "All checks pass" not in diagnostics


def test_examples_teach_inherited_tool_declarations() -> None:
    """Keep both ordinary-Markdown and earlier-question examples executable in order."""
    live = json.loads((ROOT / "examples/live-variables-and-tools.ipynb").read_text())
    cells = live["cells"]
    declaration = next(index for index, cell in enumerate(cells)
                       if cell["id"] == "live-tool-declaration")
    questions = [index for index, cell in enumerate(cells)
                 if cell.get("metadata", {}).get("nbinlineai", {}).get("isPromptCell")]
    assert questions and declaration < min(questions)
    assert "&`record_bonus`" in "".join(cells[declaration]["source"])
    assert "&`average_score`" in "".join(cells[declaration]["source"])
    assert all("&`" not in "".join(cells[index]["source"]) for index in questions)

    quickstart = json.loads((ROOT / "examples/quickstart.ipynb").read_text())
    prompts = ["".join(cell["source"]) for cell in quickstart["cells"]
               if cell.get("metadata", {}).get("nbinlineai", {}).get("isPromptCell")]
    assert len(prompts) == 2
    assert "&`add_bonus`" in prompts[0]
    assert "&`" not in prompts[1]
