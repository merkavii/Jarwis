"""Unit tests for Vision, persistent SQLite memory, media/notes/lock, and LocalWebTools."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.automation.browser.local_browser import LocalWebTools
from app.automation.windows.local_executor import LocalWindowsExecutor
from app.core.exceptions import SecurityPermissionError
from app.memory.sqlite_store import SQLiteMemoryStore
from app.security.permissions import PermissionGuard, RiskLevel


def test_sqlite_memory_store_redacts_and_recalls(tmp_path: Path) -> None:
    store = SQLiteMemoryStore(tmp_path / "mem.db", redact_sensitive=True)
    mem_id = store.add_sync("اسم کاربر محمد است و پروژه JARVIS را می‌سازد", category="profile")
    secret_id = store.add_sync("api key is AIzaSyABCDEF1234567890XYZ", category="note")
    assert mem_id != secret_id

    found = store.search_sync("محمد")
    assert len(found) == 1
    assert "JARVIS" in found[0].content

    all_mem = store.list_all_sync()
    secret_rec = next(r for r in all_mem if r.id == secret_id)
    assert "AIzaSy" not in secret_rec.content
    assert "[REDACTED_SECRET]" in secret_rec.content

    block = store.format_context_block()
    assert "profile" in block

    assert store.delete_sync(mem_id) is True
    assert store.delete_sync(mem_id) is False


def test_web_tools_blocks_non_http() -> None:
    tools = LocalWebTools(PermissionGuard(require_confirmation_from=RiskLevel.HIGH))
    res = tools.fetch_webpage_sync("file:///C:/Windows/win.ini")
    assert res["ok"] is False


def test_save_note_and_lock_permission_guard(tmp_path: Path) -> None:
    denied = PermissionGuard(confirm_callback=lambda _r: False, require_confirmation_from=RiskLevel.HIGH)
    executor = LocalWindowsExecutor(denied)

    saved = executor.save_note_sync("test_note", "hello world", notes_dir=str(tmp_path))
    assert saved["saved"] is True
    assert Path(saved["path"]).read_text(encoding="utf-8") == "hello world"

    bad_media = executor.media_control_sync("invalid_action")
    assert bad_media["ok"] is False

    with pytest.raises(SecurityPermissionError):
        executor.lock_workstation_sync()
