"""Describe only tool capabilities actually offered to a model submission."""

from collections.abc import Mapping, Sequence

from .automatic_tools import AGENT_FRONTEND, Descriptor

_FRONTEND_READ = {"list_cells", "read_cell"}
_FRONTEND_MEDIA = {"record_camera", "record_microphone"}
_SERVER_READ = {
    "server_folder_info",
    "server_list_files",
    "server_search_files",
    "server_read_file",
}
_SERVER_WRITE = {"server_ensure_directory", "server_create_file", "server_replace_file"}
_KERNEL_EXECUTION = {"run_python", "run_shell"}


def capability_instructions(
    profile: str,
    scope: str,
    descriptors: Mapping[str, Descriptor],
    unavailable: Sequence[dict[str, str]],
) -> str:
    """Build a fixed, model-facing grant summary from final resolved descriptors."""
    lines = ["Effective tools for this question:"]
    if profile == "none":
        lines.append(
            "Automatic tools are disabled; explicit notebook declarations may still offer tools."
        )

    groups: dict[str, list[str]] = {
        key: []
        for key in (
            "frontend_read",
            "frontend_write",
            "frontend_other",
            "media",
            "server_read",
            "server_write",
            "kernel_execution",
            "kernel_other",
            "other",
        )
    }
    for name, descriptor in descriptors.items():
        identity = descriptor.identity
        if descriptor.kind == "frontend" and identity in _FRONTEND_READ:
            group = "frontend_read"
        elif descriptor.kind == "frontend" and identity in _FRONTEND_MEDIA:
            group = "media"
        elif descriptor.kind == "frontend" and identity in AGENT_FRONTEND:
            group = "frontend_write"
        elif descriptor.kind == "frontend":
            group = "frontend_other"
        elif descriptor.kind == "server" and identity in _SERVER_READ:
            group = "server_read"
        elif descriptor.kind == "server" and identity in _SERVER_WRITE:
            group = "server_write"
        elif descriptor.kind == "kernel_builtin" and identity in _KERNEL_EXECUTION:
            group = "kernel_execution"
        elif descriptor.kind == "kernel":
            group = "kernel_other"
        else:
            group = "other"
        groups[group].append(name)

    def add(group: str, description: str) -> None:
        if groups[group]:
            lines.append(description + ": " + ", ".join(groups[group]) + ".")

    add("frontend_read", "Read-only inspection of the originating live notebook")
    add("server_read", "Read-only inspection of server files")
    add("frontend_write", "Live notebook or browser actions that may change the document")
    add(
        "frontend_other",
        "Other browser operations; follow their schemas because they may read, record, or change the originating document or files",
    )
    add("server_write", "Server file or folder writes")
    add("kernel_execution", "Fresh subprocess execution on the bound kernel machine")
    add("media", "Browser camera or microphone recordings")
    add(
        "kernel_other",
        "Explicit kernel functions; their names and schemas do not prove they are read-only and they may have side effects",
    )
    add(
        "other", "Other registered tools; follow their schemas and do not assume they are read-only"
    )

    if groups["server_read"] or groups["server_write"]:
        if scope == "project":
            lines.append(
                "Server file and folder tools are scoped to the authorized server root; paths are relative to that root."
            )
        else:
            lines.append(
                "Server file and folder tools are scoped to the originating notebook folder; paths are relative to that folder."
            )
    if groups["kernel_execution"] or groups["kernel_other"]:
        lines.append(
            "Kernel functions and subprocesses use the kernel machine's cwd and OS-user permissions. The server file scope does not sandbox kernel subprocesses or functions."
        )
    if groups["media"]:
        lines.append(
            "The offered recording tools default to save_to='auto', which writes a new file in assets beside the notebook; save_to=None keeps the recording in memory. Browser permission is required."
        )
    if unavailable:
        omitted = ", ".join(item["name"] for item in unavailable if item["name"] not in descriptors)
        if omitted:
            lines.append(
                "Unavailable automatic tools are not offered and cannot be called: " + omitted + "."
            )
    if not descriptors:
        lines.append("No tools are offered for this question.")
    lines.append(
        "Call only tools actually offered for this question; never infer additional access from the profile name."
    )
    return "\n".join(lines)
