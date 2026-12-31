"""Local server-file scope, checked writes, and authorization boundaries."""

import asyncio
import hashlib
import json
import os
import stat
import threading
from types import SimpleNamespace

import pytest
from jupyter_server.auth.authorizer import AllowAllAuthorizer
from jupyter_server.services.contents.filemanager import FileContentsManager
from jupyter_server.services.contents.largefilemanager import AsyncLargeFileManager

from nbinlineai.server_file_tools import availability, dispatch, freeze_scope, write_availability


class Sessions:
    def __init__(self, session):
        self.session = session

    async def get_session(self, *, session_id):
        return self.session


def setup(tmp_path):
    root = tmp_path / "project"
    folder = root / "work"
    folder.mkdir(parents=True)
    (folder / "book.ipynb").write_text("{}")
    manager = FileContentsManager(root_dir=str(root))
    session = {"id": "s", "path": "work/book.ipynb", "type": "notebook", "kernel": {"id": "k"}}
    scope = freeze_scope(manager, session, "k", "notebook")
    dispatcher = SimpleNamespace(sessions=Sessions(session))
    handler = SimpleNamespace(current_user=object())
    return folder, manager, session, scope, dispatcher, handler


async def call(scope, manager, dispatcher, handler, name, args):
    return json.loads(await dispatch(scope, manager, AllowAllAuthorizer(), handler,
                                     dispatcher, name, args))


def test_read_create_replace_and_conflict(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    created = asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                         {"path": "hello.txt", "content": "first"}))
    assert created["location"] == "server"
    assert (folder / "hello.txt").read_text() == "first"
    with pytest.raises(ValueError, match="already exists"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                   {"path": "hello.txt", "content": "second"}))
    read = asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file", {"path": "hello.txt"}))
    assert read["sha256"] == hashlib.sha256(b"first").hexdigest()
    with pytest.raises(ValueError, match="hash"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_replace_file",
                   {"path": "hello.txt", "content": "second", "expected_sha256": "0" * 64}))
    replaced = asyncio.run(call(scope, manager, dispatcher, handler, "server_replace_file",
                          {"path": "hello.txt", "content": "second", "expected_sha256": read["sha256"]}))
    assert replaced["sha256"] == hashlib.sha256(b"second").hexdigest()
    assert (folder / "hello.txt").read_text() == "second"


def test_folder_info_is_read_only_and_ensure_is_idempotent(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    info = asyncio.run(call(scope, manager, dispatcher, handler, "server_folder_info", {}))
    assert info == {"location": "server", "scope": "notebook", "notebook_directory": "work",
                    "folders": {"assets": {"path": "assets", "status": "missing"},
                                "data": {"path": "data", "status": "missing"}}}
    assert sorted(path.name for path in folder.iterdir()) == ["book.ipynb"]
    first = asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                             {"path": "assets/charts"}))
    second = asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                              {"path": "assets/charts"}))
    assert first == {"location": "server", "path": "assets/charts", "status": "created"}
    assert second == {"location": "server", "path": "assets/charts", "status": "exists"}
    assert (folder / "assets/charts").is_dir()
    assert asyncio.run(call(scope, manager, dispatcher, handler, "server_folder_info", {}))[
        "folders"]["assets"]["status"] == "exists"


def test_ensure_directory_rejects_hidden_symlink_file_and_stale_session(tmp_path):
    folder, manager, session, scope, dispatcher, handler = setup(tmp_path)
    (folder / "ordinary.txt").write_text("hello")
    (folder / "outside").symlink_to(tmp_path, target_is_directory=True)
    for path in (".env", "credentials", "../escape", "outside/nested", "ordinary.txt/nested"):
        with pytest.raises((OSError, ValueError)):
            asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                             {"path": path}))
    assert not (tmp_path / "nested").exists()
    session["kernel"]["id"] = "different"
    with pytest.raises(ValueError, match="changed"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                         {"path": "data"}))
    assert not (folder / "data").exists()


def test_ensure_directory_follows_contents_write_availability(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    manager.pre_save_hook = lambda *_args, **_kwargs: None
    with pytest.raises(ValueError, match="save hooks"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                         {"path": "data"}))
    assert not (folder / "data").exists()
    assert asyncio.run(call(scope, manager, dispatcher, handler, "server_folder_info", {}))[
        "folders"]["data"]["status"] == "missing"


def test_folder_info_uses_project_scope_paths_without_creation(tmp_path):
    folder, manager, session, _scope, dispatcher, handler = setup(tmp_path)
    scope = freeze_scope(manager, session, "k", "project")
    result = asyncio.run(call(scope, manager, dispatcher, handler, "server_folder_info", {}))
    assert result["scope"] == "project"
    assert result["folders"]["assets"] == {"path": "work/assets", "status": "missing"}
    assert sorted(path.name for path in folder.iterdir()) == ["book.ipynb"]


def test_ensure_directory_requires_contents_write_authorization(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    actions = []

    def authorize(_self, _handler, _user, action, resource):
        actions.append((action, resource))
        return action == "read"

    monkeypatch.setattr(AllowAllAuthorizer, "is_authorized", authorize)
    assert asyncio.run(call(scope, manager, dispatcher, handler, "server_folder_info", {}))[
        "folders"]["data"]["status"] == "missing"
    with pytest.raises(ValueError, match="not authorized"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_ensure_directory",
                         {"path": "data"}))
    assert actions == [("read", "contents"), ("write", "contents")]
    assert not (folder / "data").exists()


def test_direct_hidden_symlink_and_notebook_edits_rejected(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    (folder / ".env").write_text("secret")
    (folder / "public.txt").write_text("public")
    (folder / "link.txt").symlink_to(tmp_path / "outside.txt")
    entries = asyncio.run(call(scope, manager, dispatcher, handler, "server_list_files", {}))
    assert [item["path"] for item in entries["entries"]] == ["book.ipynb", "public.txt"]
    for path in (".env", "../outside.txt", "link.txt"):
        with pytest.raises((ValueError, OSError)):
            asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file", {"path": path}))
    with pytest.raises(ValueError, match="Notebook files"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                   {"path": "other.ipynb", "content": "{}"}))


def test_session_path_drift_invalidates_scope(tmp_path):
    folder, manager, session, scope, dispatcher, handler = setup(tmp_path)
    (folder / "file.txt").write_text("hello")
    session["path"] = "other/book.ipynb"
    with pytest.raises(ValueError, match="changed"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file", {"path": "file.txt"}))


def test_custom_contents_manager_and_authorizer_unavailable(tmp_path):
    _folder, manager, *_ = setup(tmp_path)

    class CustomManager(FileContentsManager):
        pass

    assert availability(CustomManager(root_dir=manager.root_dir), AllowAllAuthorizer())
    assert availability(manager, object())
    assert availability(AsyncLargeFileManager(root_dir=manager.root_dir), AllowAllAuthorizer()) is None


def test_async_default_manager_uses_local_visibility(tmp_path):
    folder, _manager, session, _scope, dispatcher, handler = setup(tmp_path)
    manager = AsyncLargeFileManager(root_dir=str(folder.parent))
    scope = freeze_scope(manager, session, "k", "notebook")
    (folder / "nested").mkdir()
    (folder / "nested" / "match.txt").write_text("needle")
    result = asyncio.run(call(scope, manager, dispatcher, handler, "server_search_files",
                              {"query": "needle"}))
    assert result["entries"] == [{"path": "nested/match.txt", "type": "file"}]


@pytest.mark.parametrize("hook", ["pre_save_hook", "post_save_hook", "_pre_save_hooks", "_post_save_hooks"])
def test_save_hooks_disable_writes_without_disabling_reads(tmp_path, hook):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    (folder / "file.txt").write_text("original")
    veto = lambda *_args, **_kwargs: pytest.fail("Atomic file tools must not bypass or invoke save hooks")
    setattr(manager, hook, [veto] if hook.startswith("_") else veto)
    assert availability(manager, AllowAllAuthorizer()) is None
    assert "save hooks" in write_availability(manager)
    assert asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file",
                            {"path": "file.txt"}))["content"] == "original"
    for name, args in [
        ("server_create_file", {"path": "new.txt", "content": "new"}),
        ("server_replace_file", {"path": "file.txt", "content": "new",
                                 "expected_sha256": hashlib.sha256(b"original").hexdigest()}),
    ]:
        with pytest.raises(ValueError, match="save hooks"):
            asyncio.run(call(scope, manager, dispatcher, handler, name, args))
    assert not (folder / "new.txt").exists()
    assert (folder / "file.txt").read_text() == "original"
    assert not list(folder.glob(".nbinlineai-*"))


def test_save_hook_configured_while_staging_stops_publication(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    fsync = os.fsync

    def configured_during_write(fd):
        fsync(fd)
        manager.pre_save_hook = lambda *_args, **_kwargs: None

    monkeypatch.setattr(os, "fsync", configured_during_write)
    with pytest.raises(ValueError, match="save hooks"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                         {"path": "new.txt", "content": "new"}))
    assert not (folder / "new.txt").exists()
    assert not list(folder.glob(".nbinlineai-*"))


def test_renamed_notebook_ancestor_cannot_redirect_scope(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside")
    folder.rename(folder.with_name("work-old"))
    folder.symlink_to(outside, target_is_directory=True)
    with pytest.raises((OSError, ValueError)):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file", {"path": "secret.txt"}))


def test_contents_root_change_invalidates_frozen_scope(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    (folder / "file.txt").write_text("old root")
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    manager.root_dir = str(alternate)
    with pytest.raises(ValueError, match="root changed"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file", {"path": "file.txt"}))


def test_native_hide_globs_apply_to_listing_search_and_direct_read(tmp_path):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    manager.hide_globs = ["*.secret"]
    (folder / "blocked.secret").write_text("needle")
    (folder / "visible.txt").write_text("needle")
    listed = asyncio.run(call(scope, manager, dispatcher, handler, "server_list_files", {}))
    assert "blocked.secret" not in [item["path"] for item in listed["entries"]]
    found = asyncio.run(call(scope, manager, dispatcher, handler, "server_search_files", {"query": "needle"}))
    assert found["entries"] == [{"path": "visible.txt", "type": "file"}]
    with pytest.raises(ValueError, match="Hidden"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file",
                         {"path": "blocked.secret"}))


def test_bounded_scan_never_materializes_directory_listing(tmp_path, monkeypatch):
    _folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    seen = 0

    class Entry:
        def __init__(self, index):
            self.name = f"missing-{index}.txt"

        def stat(self, *, follow_symlinks):
            return SimpleNamespace(st_mode=stat.S_IFREG, st_size=0)

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def __iter__(self):
            return self

        def __next__(self):
            nonlocal seen
            seen += 1
            return Entry(seen)

    monkeypatch.setattr(server_file_tools.os, "scandir", lambda _fd: Stream())
    listed = asyncio.run(call(scope, manager, dispatcher, handler, "server_list_files", {}))
    assert listed["truncated"] and seen <= 101
    seen = 0
    found = asyncio.run(call(scope, manager, dispatcher, handler, "server_search_files", {"query": "x"}))
    assert found["truncated"] and seen <= 501


def test_changed_file_never_returns_incomplete_hash(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    target = folder / "unstable.txt"
    target.write_text("original")
    original_read = os.read
    changed = False

    def changing_read(fd, amount):
        nonlocal changed
        data = original_read(fd, amount)
        if not changed:
            changed = True
            target.write_text("changed!")
        return data

    monkeypatch.setattr(server_file_tools.os, "read", changing_read)
    with pytest.raises(ValueError, match="changed during read"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_read_file",
                         {"path": "unstable.txt"}))


def test_staging_write_failure_leaves_no_partial_created_file(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    def fail_write(_fd, _data):
        raise OSError("synthetic write failure")

    monkeypatch.setattr(server_file_tools, "_write_all", fail_write)
    with pytest.raises(OSError, match="synthetic"):
        asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                         {"path": "new.txt", "content": "unpublished"}))
    assert not (folder / "new.txt").exists()
    assert not list(folder.glob(".nbinlineai-*"))


def test_mutating_timeout_returns_uncertain_do_not_retry(tmp_path, monkeypatch):
    _folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    async def timeout(awaitable, *, timeout):
        awaitable.cancel()
        raise TimeoutError

    monkeypatch.setattr(server_file_tools.asyncio, "wait_for", timeout)
    result = asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                              {"path": "new.txt", "content": "value"}))
    assert result["status"] == "uncertain"
    assert result["do_not_retry"] is True


def test_post_publication_sync_failure_is_uncertain(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    original_fsync = os.fsync
    calls = 0

    def fail_parent_sync(fd):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("synthetic sync failure")
        return original_fsync(fd)

    monkeypatch.setattr(server_file_tools.os, "fsync", fail_parent_sync)
    result = asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                              {"path": "new.txt", "content": "value"}))
    assert result["status"] == "uncertain" and result["do_not_retry"] is True
    assert (folder / "new.txt").read_text() == "value"


def test_post_publication_staging_cleanup_failure_is_uncertain(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    def fail_unlink(_path, *, dir_fd):
        raise OSError("synthetic cleanup failure")

    monkeypatch.setattr(server_file_tools.os, "unlink", fail_unlink)
    created = asyncio.run(call(scope, manager, dispatcher, handler, "server_create_file",
                               {"path": "new.txt", "content": "value"}))
    assert created["status"] == "uncertain" and created["do_not_retry"] is True
    assert (folder / "new.txt").read_text() == "value"

    target = folder / "old.txt"
    target.write_text("old")
    replaced = asyncio.run(call(scope, manager, dispatcher, handler, "server_replace_file",
                                {"path": "old.txt", "content": "new",
                                 "expected_sha256": hashlib.sha256(b"old").hexdigest()}))
    assert replaced["status"] == "uncertain" and replaced["do_not_retry"] is True
    assert target.read_text() == "new"


def test_cancelled_staged_create_cleans_temp_without_publishing(tmp_path, monkeypatch):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    staged = threading.Event()
    release = threading.Event()
    original_write = server_file_tools._write_all

    def blocking_write(fd, data):
        staged.set()
        assert release.wait(timeout=3)
        original_write(fd, data)

    monkeypatch.setattr(server_file_tools, "_write_all", blocking_write)

    async def run():
        task = asyncio.create_task(server_file_tools.dispatch(
            scope, manager, AllowAllAuthorizer(), handler, dispatcher,
            "server_create_file", {"path": "cancelled.txt", "content": "value"},
        ))
        assert await asyncio.wait_for(asyncio.to_thread(staged.wait, 2), timeout=3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        release.set()
        await asyncio.gather(*list(server_file_tools._PENDING_MUTATIONS), return_exceptions=True)

    asyncio.run(run())
    assert not (folder / "cancelled.txt").exists()
    assert not list(folder.glob(".nbinlineai-*"))


def test_cancel_after_publication_tracks_uncertain_outcome(tmp_path, monkeypatch, caplog):
    folder, manager, _session, scope, dispatcher, handler = setup(tmp_path)
    from nbinlineai import server_file_tools

    linked = threading.Event()
    release = threading.Event()
    original_link = os.link

    def blocking_link(*args, **kwargs):
        original_link(*args, **kwargs)
        linked.set()
        assert release.wait(timeout=3)

    monkeypatch.setattr(server_file_tools.os, "link", blocking_link)

    async def run():
        task = asyncio.create_task(server_file_tools.dispatch(
            scope, manager, AllowAllAuthorizer(), handler, dispatcher,
            "server_create_file", {"path": "published.txt", "content": "value"},
        ))
        assert await asyncio.wait_for(asyncio.to_thread(linked.wait, 2), timeout=3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        release.set()
        await asyncio.gather(*list(server_file_tools._PENDING_MUTATIONS), return_exceptions=True)
        await asyncio.sleep(0)  # Let the tracked completion callback report publication.

    asyncio.run(run())
    assert (folder / "published.txt").read_text() == "value"
    assert "may have published" in caplog.text
