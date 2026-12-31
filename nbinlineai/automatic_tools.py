"""Host-owned automatic capability descriptors and provider schemas."""

import inspect
from dataclasses import dataclass

from .tool_schema import fastllm_tool
from .tools import SPECIAL_TOOL_FUNCTIONS, TOOL_FUNCTIONS

MAX_OFFERED_TOOLS = 128
CORE_FRONTEND = ("list_cells", "read_cell")
AGENT_FRONTEND = (
    "insert_markdown", "insert_code", "replace_cell", "cell_str_replace",
    "cell_insert_line", "cell_replace_lines", "delete_cell", "move_cell",
    "copy_cell", "split_cell", "merge_cells",
)
MEDIA_FRONTEND = ("record_camera", "record_microphone")
KERNEL_EXECUTION = ("run_python", "run_shell")
SERVER_READ = ("server_folder_info", "server_list_files", "server_search_files", "server_read_file")
SERVER_WRITE = ("server_ensure_directory", "server_create_file", "server_replace_file")


@dataclass(frozen=True)
class Descriptor:
    name: str
    kind: str
    identity: str
    schema: dict


def _schema(name: str, function) -> dict:
    try:
        from fastcore.docments import docments

        documentation = docments(function, eval_str=False, returns=False)
    except (ImportError, OSError, TypeError, ValueError):
        documentation = {}
    params = {}
    for parameter in inspect.signature(function).parameters.values():
        ann = parameter.annotation
        type_name = "str" if ann is inspect.Parameter.empty else (
            ann.__name__ if isinstance(ann, type) else str(ann)
        )
        description = documentation.get(parameter.name) if isinstance(documentation, dict) else None
        item = {"type": type_name, "description": description or parameter.name}
        if parameter.default is not inspect.Parameter.empty:
            item["default"] = repr(parameter.default)
        params[parameter.name] = item
    return fastllm_tool(name, {"docstring": inspect.getdoc(function) or "", "parameters": params})


def _server(name: str, description: str, properties: dict, required: list[str]) -> Descriptor:
    return Descriptor(name, "server", name, {
        "type": "function", "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required},
        "strict": False,
    })


def _string(description: str) -> dict:
    return {"type": "string", "description": description}


SERVER_DESCRIPTORS = {
    item.name: item for item in (
        _server("server_folder_info", "Show the notebook folder and whether its assets and data folders exist; does not create folders.",
                {}, []),
        _server("server_list_files", "List bounded visible entries in a server folder. Paths are relative to the selected server scope.",
                {"path": _string("Relative folder; empty for scope root")}, []),
        _server("server_search_files", "Search bounded text files in one server folder for a literal query.",
                {"path": _string("Relative folder; empty for scope root"), "query": _string("Literal text to find")}, ["query"]),
        _server("server_read_file", "Read bounded UTF-8 text from a server file; result identifies server location and truncation.",
                {"path": _string("Relative server file path")}, ["path"]),
        _server("server_ensure_directory", "Create a visible server folder and missing parents within the selected scope; report created or exists.",
                {"path": _string("Relative server folder path")}, ["path"]),
        _server("server_create_file", "Create a new server text file without overwriting; never edit notebooks.",
                {"path": _string("Relative server file path"), "content": _string("UTF-8 text")}, ["path", "content"]),
        _server("server_replace_file", "Replace a server text file when its full SHA-256 hash still matches.",
                {"path": _string("Relative server file path"), "content": _string("UTF-8 text"),
                 "expected_sha256": _string("SHA-256 of full current file")}, ["path", "content", "expected_sha256"]),
    )
}


def select(profile: str, media: bool, *, server_unavailable: str | None,
           kernel_unavailable: str | None,
           server_write_unavailable: str | None = None) -> tuple[dict[str, Descriptor], list[dict[str, str]]]:
    """Return the enabled small profile and capability-specific unavailable reasons."""
    selected: dict[str, Descriptor] = {}
    unavailable: list[dict[str, str]] = []
    if profile == "none":
        return selected, unavailable
    frontend = [*CORE_FRONTEND]
    server = [*SERVER_READ]
    if profile == "agent":
        frontend.extend(AGENT_FRONTEND)
        server.extend(SERVER_WRITE)
    if media:
        frontend.extend(MEDIA_FRONTEND)
    for name in frontend:
        selected[name] = Descriptor(name, "frontend", name, _schema(name, SPECIAL_TOOL_FUNCTIONS[name]))
    for name in server:
        reason = server_unavailable or (server_write_unavailable if name in SERVER_WRITE else None)
        if reason:
            unavailable.append({"name": name, "reason": reason})
        else:
            selected[name] = SERVER_DESCRIPTORS[name]
    if profile == "agent":
        for name in KERNEL_EXECUTION:
            if kernel_unavailable:
                unavailable.append({"name": name, "reason": kernel_unavailable})
            else:
                selected[name] = Descriptor(name, "kernel_builtin", name, _schema(name, TOOL_FUNCTIONS[name]))
    return selected, unavailable
