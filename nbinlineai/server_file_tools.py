"""Small, scoped file operations on a compatible local Jupyter ContentsManager."""

import asyncio
import hashlib
import inspect
import logging
import os
import re
import secrets
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from jupyter_server.auth.authorizer import AllowAllAuthorizer
from jupyter_server.services.contents.filemanager import (
    AsyncFileContentsManager,
    FileContentsManager,
)
from jupyter_server.services.contents.largefilemanager import (
    AsyncLargeFileManager,
    LargeFileManager,
)

MAX_READ = 16_000
MAX_FILE = 1_000_000
MAX_ENTRIES = 100
MAX_SCAN = 500
MAX_SEARCH_BYTES = 2_000_000
MAX_SECONDS = 2.0
LOGGER = logging.getLogger(__name__)
_PENDING_MUTATIONS: set[asyncio.Task] = set()
_BLOCKED = re.compile(
    r"(?:^|/)(?:\.[^/]*|__pycache__|node_modules|"
    r"(?:credentials?|secrets?|passwords?|tokens?)(?:[._-][^/]*)?|"
    r"id_(?:rsa|ed25519|ecdsa)|authorized_keys|[^/]*\.(?:pem|key|p12|pfx))(?=/|$)", re.IGNORECASE,
)


@dataclass(frozen=True)
class ServerFileScope:
    session_id: str
    notebook_path: str
    kernel_id: str
    root: Path
    scope: Path
    mode: str
    scope_parts: tuple[str, ...]
    root_identity: tuple[int, int]
    scope_identity: tuple[int, int]


@dataclass
class _MutationControl:
    cancelled: Event
    published: bool = False


def _before_publication(control: _MutationControl | None, manager=None) -> None:
    if control is not None and control.cancelled.is_set():
        raise ValueError("File operation was cancelled before publication")
    if manager is not None and (reason := write_availability(manager)):
        raise ValueError(reason)


def _uncertain(path: str, message: str) -> dict:
    return {"location": "server", "path": path, "status": "uncertain",
            "do_not_retry": True, "message": message}


def _cleanup_staging(parent: int, temp: str, *, published: bool) -> bool:
    """Return whether cleanup failed after publication; never unlink the leaf."""
    try:
        os.unlink(temp, dir_fd=parent)
    except FileNotFoundError:
        return False
    except OSError:
        if published:
            return True
        raise
    return False


def _track_uncertain_worker(task: asyncio.Task, control: _MutationControl) -> None:
    _PENDING_MUTATIONS.add(task)

    def finished(completed: asyncio.Task) -> None:
        _PENDING_MUTATIONS.discard(completed)
        if not completed.cancelled():
            error = completed.exception()  # Consume worker errors after the HTTP task has gone.
            if error is not None and not control.published:
                LOGGER.debug("Cancelled server file worker stopped before publication: %s", type(error).__name__)
        if control.published:
            LOGGER.warning("A cancelled or timed-out server file operation may have published; inspect before retry")

    task.add_done_callback(finished)


def _identity(fd: int) -> tuple[int, int]:
    details = os.fstat(fd)
    return details.st_dev, details.st_ino


def _open_directory_chain(root: Path, parts: tuple[str, ...] = ()) -> tuple[int, tuple[int, int]]:
    """Walk from filesystem root; no path component can turn into a symlink."""
    fd = os.open(root.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in (*root.parts[1:], *parts):
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd, _identity(fd)
    except BaseException:
        os.close(fd)
        raise


def _open_scope(scope: ServerFileScope) -> int:
    root_fd, identity = _open_directory_chain(scope.root)
    if identity != scope.root_identity:
        os.close(root_fd)
        raise ValueError("Server root changed during the prompt")
    fd = root_fd
    try:
        for part in scope.scope_parts:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        if _identity(fd) != scope.scope_identity:
            raise ValueError("Notebook folder changed during the prompt")
        return fd
    except BaseException:
        os.close(fd)
        raise


def availability(manager, authorizer) -> str | None:
    if os.name != "posix" or not all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_DIRECTORY")):
        return "Server files require local descriptor-safe filesystem operations"
    if type(manager) not in (FileContentsManager, AsyncFileContentsManager,
                            LargeFileManager, AsyncLargeFileManager):
        return "Server files require a native local FileContentsManager"
    if type(authorizer) is not AllowAllAuthorizer:
        return "Server files require compatible contents authorization semantics"
    try:
        root = Path(manager.root_dir).resolve(strict=True)
        if not root.is_dir():
            raise ValueError
    except (OSError, ValueError, TypeError):
        return "Server file root is unavailable"
    return None


def write_availability(manager) -> str | None:
    """Atomic writes cannot preserve a configured ContentsManager save hook."""
    if any(getattr(manager, name, None) for name in (
        "pre_save_hook", "post_save_hook", "_pre_save_hooks", "_post_save_hooks",
    )):
        return "Server file writes are unavailable with configured ContentsManager save hooks"
    return None


def freeze_scope(manager, session: dict, kernel_id: str, mode: str) -> ServerFileScope:
    if mode not in ("notebook", "project"):
        raise ValueError("Invalid server file scope")
    root = Path(manager.root_dir).resolve(strict=True)
    path = session.get("path")
    if session.get("type") != "notebook" or not isinstance(path, str) or not path.endswith(".ipynb"):
        raise ValueError("Notebook session path is unavailable")
    parts = _parts(path)
    scope_parts = parts[:-1] if mode == "notebook" else ()
    root_fd, root_identity = _open_directory_chain(root)
    os.close(root_fd)
    scope_fd, scope_identity = _open_directory_chain(root, scope_parts)
    try:
        # An unsaved notebook may not have a file yet. An existing path must
        # be an ordinary file, never a symlink to another server location.
        if mode == "notebook":
            notebook_parent_fd = scope_fd
        else:
            notebook_parent_fd, _ = _open_directory_chain(root, parts[:-1])
        try:
            try:
                notebook_info = os.stat(parts[-1], dir_fd=notebook_parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                notebook_info = None
            if notebook_info is not None and not stat.S_ISREG(notebook_info.st_mode):
                raise ValueError("Notebook path is unavailable")
        finally:
            if notebook_parent_fd != scope_fd:
                os.close(notebook_parent_fd)
    finally:
        os.close(scope_fd)
    return ServerFileScope(session["id"], path, kernel_id, root,
                           root.joinpath(*scope_parts), mode, scope_parts,
                           root_identity, scope_identity)


def _parts(path: str) -> tuple[str, ...]:
    if not isinstance(path, str) or not path or len(path) > 500 or "\\" in path or path.startswith("/"):
        raise ValueError("Path must be relative to the selected server folder")
    parts = tuple(path.split("/"))
    if any(part in ("", ".", "..") or "\x00" in part for part in parts):
        raise ValueError("Path must be normalized within the selected server folder")
    if _BLOCKED.search(path) or any(part.startswith(".") for part in parts):
        raise ValueError("Hidden or credential paths are unavailable")
    return parts


def validate_arguments(name: str, args: dict) -> None:
    """Validate every model-controlled file argument before a tool group runs."""
    if not isinstance(args, dict):
        raise TypeError("Server file arguments must be an object")
    if name not in ("server_folder_info", "server_list_files", "server_search_files",
                    "server_read_file", "server_ensure_directory", "server_create_file",
                    "server_replace_file"):
        raise ValueError("Unknown server file tool")
    allowed = set() if name == "server_folder_info" else {"path"}
    required = set()
    if name == "server_search_files":
        allowed.add("query")
        required.add("query")
    elif name in ("server_create_file", "server_replace_file"):
        allowed.add("content")
        required.update(("path", "content"))
        if name == "server_replace_file":
            allowed.add("expected_sha256")
            required.add("expected_sha256")
    elif name in ("server_read_file", "server_ensure_directory"):
        required.add("path")
    if set(args) - allowed or required - set(args):
        raise ValueError("Invalid server file arguments")
    path = args.get("path", "")
    if not isinstance(path, str):
        raise TypeError("path must be relative text")
    if path:
        _parts(path)
    elif name not in ("server_folder_info", "server_list_files", "server_search_files"):
        raise ValueError("path is required")
    if name == "server_search_files":
        query = args["query"]
        if not isinstance(query, str) or not 1 <= len(query) <= 200:
            raise ValueError("query must be 1 to 200 characters")
    if name in ("server_create_file", "server_replace_file"):
        if path.lower().endswith(".ipynb"):
            raise ValueError("Notebook files cannot be edited by server file tools")
        content = args["content"]
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_READ:
            raise ValueError("content must be UTF-8 text of at most 16000 bytes")
    if name == "server_replace_file":
        expected = args["expected_sha256"]
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("expected_sha256 must be a SHA-256 digest")


def _checked_path(scope: ServerFileScope, manager, path: str) -> tuple[str, ...]:
    parts = _parts(path)
    if any(not manager.should_list(part) for part in (*scope.scope_parts, *parts)):
        raise ValueError("Hidden paths are unavailable")
    relative = "/".join((*scope.scope_parts, *parts))
    # The async variants override is_hidden with a coroutine. All four exact
    # allowlisted local implementations share this synchronous visibility rule.
    if FileContentsManager.is_hidden(manager, relative):
        raise ValueError("Hidden paths are unavailable")
    return parts


def _open_parent(scope: ServerFileScope, parts: tuple[str, ...]) -> tuple[int, str]:
    fd = _open_scope(scope)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd, parts[-1]
    except BaseException:
        os.close(fd)
        raise


def _open_folder(scope: ServerFileScope, parts: tuple[str, ...]) -> int:
    fd = _open_scope(scope)
    try:
        for part in parts:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _folder_info(scope: ServerFileScope, manager) -> dict:
    notebook_parts = _parts(scope.notebook_path)[:-1]
    notebook_directory = "/".join(notebook_parts) or "."
    folders = {}
    for name in ("assets", "data"):
        parts = (name,) if scope.mode == "notebook" else (*notebook_parts, name)
        path = "/".join(parts)
        _checked_path(scope, manager, path)
        parent, leaf = _open_parent(scope, parts)
        try:
            try:
                details = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                status = "missing"
            else:
                status = "exists" if stat.S_ISDIR(details.st_mode) else "unavailable"
        finally:
            os.close(parent)
        folders[name] = {"path": path, "status": status}
    return {"location": "server", "scope": scope.mode,
            "notebook_directory": notebook_directory, "folders": folders}


def _ensure_directory(scope: ServerFileScope, manager, path: str,
                      control: _MutationControl | None) -> dict:
    parts = _checked_path(scope, manager, path)
    fd = _open_scope(scope)
    created = False
    try:
        for index, part in enumerate(parts):
            _before_publication(control, manager)
            try:
                os.mkdir(part, 0o700, dir_fd=fd)
            except FileExistsError:
                pass
            else:
                if index == len(parts) - 1:
                    created = True
                if control is not None:
                    control.published = True
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return {"location": "server", "path": path,
                "status": "created" if created else "exists"}
    finally:
        os.close(fd)


def _read_verified_fd(fd: int) -> bytes:
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("Only ordinary files can be read")
    if before.st_size > MAX_FILE:
        raise ValueError("File is too large to read")
    chunks = []
    remaining = MAX_FILE + 1
    while remaining:
        chunk = os.read(fd, min(65_536, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    data = b"".join(chunks)
    after = os.fstat(fd)
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
            before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size,
                                  after.st_mtime_ns, after.st_ctime_ns) or len(data) != before.st_size:
        raise ValueError("File changed during read; re-read before using its hash")
    if len(data) > MAX_FILE:
        raise ValueError("File is too large to read")
    if b"\x00" in data:
        raise ValueError("Binary files are unavailable")
    data.decode("utf-8")
    return data


def _read(scope: ServerFileScope, manager, path: str) -> tuple[bytes, bool]:
    parts = _checked_path(scope, manager, path)
    parent, leaf = _open_parent(scope, parts)
    try:
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            data = _read_verified_fd(fd)
            return data, len(data) > MAX_READ
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def _list(scope: ServerFileScope, manager, path: str) -> dict:
    parts = _checked_path(scope, manager, path) if path else ()
    fd = _open_folder(scope, parts)
    deadline = time.monotonic() + MAX_SECONDS
    try:
        entries = []
        scanned = 0
        truncated = False
        with os.scandir(fd) as iterator:
            while True:
                if time.monotonic() >= deadline:
                    truncated = True
                    break
                try:
                    entry = next(iterator)
                except StopIteration:
                    break
                if scanned >= MAX_SCAN:
                    truncated = True
                    break
                scanned += 1
                rel = "/".join((*parts, entry.name))
                try:
                    _checked_path(scope, manager, rel)
                    item = entry.stat(follow_symlinks=False)
                    if stat.S_ISLNK(item.st_mode) or not (stat.S_ISREG(item.st_mode) or stat.S_ISDIR(item.st_mode)):
                        continue
                    entries.append({"path": rel, "type": "directory" if stat.S_ISDIR(item.st_mode) else "file"})
                    if len(entries) >= MAX_ENTRIES:
                        try:
                            next(iterator)
                        except StopIteration:
                            truncated = False
                        else:
                            truncated = True
                        break
                except (OSError, UnicodeError, ValueError):
                    continue
        return {"location": "server", "entries": sorted(entries, key=lambda item: item["path"]),
                "truncated": truncated}
    finally:
        os.close(fd)


def _search(scope: ServerFileScope, manager, path: str, query: str) -> dict:
    parts = _checked_path(scope, manager, path) if path else ()
    stack = [parts]
    deadline = time.monotonic() + MAX_SECONDS
    scanned = 0
    scanned_bytes = 0
    matches = []
    truncated = False
    while stack:
        if scanned >= MAX_SCAN or scanned_bytes >= MAX_SEARCH_BYTES or time.monotonic() >= deadline:
            truncated = True
            break
        parent_parts = stack.pop()
        try:
            fd = _open_folder(scope, parent_parts)
        except (OSError, ValueError):
            continue
        try:
            with os.scandir(fd) as iterator:
                while True:
                    if scanned >= MAX_SCAN or scanned_bytes >= MAX_SEARCH_BYTES or time.monotonic() >= deadline:
                        truncated = True
                        break
                    try:
                        entry = next(iterator)
                    except StopIteration:
                        break
                    scanned += 1
                    rel_parts = (*parent_parts, entry.name)
                    rel = "/".join(rel_parts)
                    try:
                        _checked_path(scope, manager, rel)
                        item = entry.stat(follow_symlinks=False)
                        if stat.S_ISDIR(item.st_mode):
                            stack.append(rel_parts)
                        elif stat.S_ISREG(item.st_mode) and item.st_size <= MAX_FILE:
                            scanned_bytes += item.st_size
                            if scanned_bytes > MAX_SEARCH_BYTES:
                                truncated = True
                                break
                            content, _ = _read(scope, manager, rel)
                            if query.casefold() in content.decode("utf-8").casefold():
                                matches.append({"path": rel, "type": "file"})
                                if len(matches) >= MAX_ENTRIES:
                                    truncated = True
                                    break
                    except (OSError, UnicodeError, ValueError):
                        continue
        finally:
            os.close(fd)
        if truncated:
            break
    return {"location": "server", "entries": sorted(matches, key=lambda item: item["path"]),
            "truncated": truncated or bool(stack)}


def _operate(scope: ServerFileScope, manager, name: str, args: dict,
             control: _MutationControl | None = None) -> dict:
    validate_arguments(name, args)
    _before_publication(control)
    path = args.get("path", "")
    if name == "server_folder_info":
        return _folder_info(scope, manager)
    if name == "server_ensure_directory":
        return _ensure_directory(scope, manager, path, control)
    if name in ("server_list_files", "server_search_files"):
        query = args.get("query") if name == "server_search_files" else None
        return _search(scope, manager, path, query) if query is not None else _list(scope, manager, path)
    if name == "server_read_file":
        data, truncated = _read(scope, manager, path)
        excerpt = data[:MAX_READ].decode("utf-8", errors="ignore")
        return {"location": "server", "path": path, "content": excerpt, "truncated": truncated,
                "sha256": hashlib.sha256(data).hexdigest()}
    _before_publication(control, manager)
    content = args["content"]
    parts = _checked_path(scope, manager, path)
    parent, leaf = _open_parent(scope, parts)
    try:
        data = content.encode("utf-8")
        if name == "server_create_file":
            temp = f".nbinlineai-{secrets.token_hex(12)}"
            fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            published = False
            uncertain = False
            try:
                try:
                    _write_all(fd, data)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                _before_publication(control, manager)
                # Hard-link publication fails if the final name already exists.
                # A failed staging write never exposes a partial leaf.
                try:
                    os.link(temp, leaf, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
                except FileExistsError as exc:
                    raise ValueError("File already exists; no file was created") from exc
                published = True
                if control is not None:
                    control.published = True
                try:
                    os.fsync(parent)
                except OSError:
                    uncertain = True
            finally:
                uncertain = _cleanup_staging(parent, temp, published=published) or uncertain
            if uncertain:
                return _uncertain(path, "File was published but durability or staging cleanup is uncertain; "
                                  "inspect before acting again")
        else:
            expected = args["expected_sha256"]
            fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            try:
                before = os.fstat(fd)
                existing = _read_verified_fd(fd)
                if hashlib.sha256(existing).hexdigest() != expected:
                    raise ValueError("File changed; expected hash does not match")
            finally:
                os.close(fd)
            temp = f".nbinlineai-{secrets.token_hex(12)}"
            temp_fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                              before.st_mode & 0o777, dir_fd=parent)
            published = False
            uncertain = False
            try:
                try:
                    _write_all(temp_fd, data)
                    os.fsync(temp_fd)
                finally:
                    os.close(temp_fd)
                current = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                if (current.st_dev, current.st_ino, current.st_mtime_ns, current.st_size) != (
                    before.st_dev, before.st_ino, before.st_mtime_ns, before.st_size
                ):
                    raise ValueError("File changed during replacement")
                _before_publication(control, manager)
                # Atomic rename is relative to the verified parent descriptor;
                # it replaces a swapped symlink itself, never its destination.
                os.replace(temp, leaf, src_dir_fd=parent, dst_dir_fd=parent)
                published = True
                if control is not None:
                    control.published = True
                try:
                    os.fsync(parent)
                except OSError:
                    uncertain = True
            finally:
                uncertain = _cleanup_staging(parent, temp, published=published) or uncertain
            if uncertain:
                return _uncertain(path, "File was replaced but durability or staging cleanup is uncertain; "
                                  "inspect before acting again")
        return {"location": "server", "path": path, "sha256": hashlib.sha256(data).hexdigest()}
    finally:
        os.close(parent)


async def dispatch(scope: ServerFileScope, manager, authorizer, handler, dispatcher,
                   name: str, arguments: dict) -> str:
    if availability(manager, authorizer):
        raise ValueError("Server file tools are unavailable")
    try:
        current_root = Path(manager.root_dir).resolve(strict=True)
    except OSError as exc:
        raise ValueError("Server contents root changed during the prompt") from exc
    if current_root != scope.root:
        raise ValueError("Server contents root changed during the prompt")
    session = await dispatcher.sessions.get_session(session_id=scope.session_id)
    if (session.get("id") != scope.session_id or session.get("path") != scope.notebook_path
            or session.get("kernel", {}).get("id") != scope.kernel_id):
        raise ValueError("Notebook session path or kernel changed during the prompt")
    if not isinstance(arguments, dict) or len(str(arguments)) > 20_000:
        raise ValueError("Tool arguments must be a small object")
    actions = (("read", "write") if name == "server_replace_file" else
               ("write",) if name in ("server_create_file", "server_ensure_directory") else ("read",))
    for action in actions:
        allowed = authorizer.is_authorized(handler, handler.current_user, action, "contents")
        if inspect.isawaitable(allowed):
            allowed = await allowed
        if allowed is not True:
            raise ValueError("Contents access is not authorized")
    import json

    mutating = name in ("server_create_file", "server_replace_file", "server_ensure_directory")
    control = _MutationControl(Event()) if mutating else None
    worker = asyncio.create_task(asyncio.to_thread(_operate, scope, manager, name, arguments, control))
    try:
        result = await asyncio.wait_for(asyncio.shield(worker), timeout=MAX_SECONDS + 2)
    except asyncio.CancelledError:
        if control is not None:
            control.cancelled.set()
            _track_uncertain_worker(worker, control)
        else:
            worker.cancel()
        raise
    except TimeoutError:
        if control is not None:
            control.cancelled.set()
            _track_uncertain_worker(worker, control)
            return json.dumps(_uncertain(arguments.get("path", ""),
                                         "File operation timed out; its final state is unknown. "
                                         "Inspect before acting again."))
        worker.cancel()
        raise
    return json.dumps(result, ensure_ascii=False)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]
