"""Local persistent SQLite long-term memory with automatic secret/PII redaction."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.memory.interfaces import LongTermMemoryProvider, MemoryRecord, redact_sensitive_text


class SQLiteMemoryStore(LongTermMemoryProvider):
    """Lightweight local persistent memory store (zero external server or download needed)."""

    def __init__(self, db_path: Path, *, redact_sensitive: bool = True) -> None:
        self._db_path = db_path
        self._redact = redact_sensitive
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _prepare(self, text: str) -> str:
        cleaned = text.strip()
        return redact_sensitive_text(cleaned) if self._redact else cleaned

    def add_sync(
        self,
        text: str,
        *,
        user_id: str = "default",
        category: str = "general",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        content = self._prepare(text)
        if not content:
            raise ValueError("Cannot store empty memory.")
        mem_id = uuid.uuid4().hex[:10]
        created = datetime.now(UTC).isoformat()
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO memories (id, user_id, category, content, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (mem_id, user_id, category or "general", content, meta_json, created),
            )
            conn.commit()
        return mem_id

    def search_sync(self, query: str, *, user_id: str = "default", limit: int = 8) -> list[MemoryRecord]:
        tokens = [t.lower() for t in query.strip().split() if len(t) >= 2]
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, user_id, category, content, metadata_json, created_at "
                "FROM memories WHERE user_id = ? ORDER BY created_at DESC LIMIT 200",
                (user_id,),
            ).fetchall()

        scored: list[tuple[int, MemoryRecord]] = []
        for mem_id, uid, category, content, meta_json, created_at in rows:
            lowered = content.lower()
            if not tokens:
                score = 1
            else:
                score = sum(2 if tok in lowered else 0 for tok in tokens)
                if query.strip().lower() in lowered:
                    score += 3
                if category.lower() in tokens:
                    score += 1
            if score > 0:
                meta = json.loads(meta_json) if meta_json else {}
                meta["category"] = category
                scored.append(
                    (
                        score,
                        MemoryRecord(
                            id=mem_id,
                            content=content,
                            user_id=uid,
                            created_at=datetime.fromisoformat(created_at),
                            metadata=meta,
                        ),
                    )
                )
        scored.sort(key=lambda item: (item[0], item[1].created_at), reverse=True)
        return [rec for _, rec in scored[: max(1, min(limit, 50))]]

    def list_all_sync(self, *, user_id: str = "default", limit: int = 25) -> list[MemoryRecord]:
        return self.search_sync("", user_id=user_id, limit=limit)

    def delete_sync(self, memory_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id.strip(),))
            conn.commit()
            return cur.rowcount > 0

    def format_context_block(self, *, user_id: str = "default", limit: int = 10) -> str:
        """Return compact bullet block of persistent facts to inject into system prompt."""
        records = self.list_all_sync(user_id=user_id, limit=limit)
        if not records:
            return ""
        lines = [f"- [{r.metadata.get('category', 'general')}] {r.content}" for r in records]
        return "\n".join(lines)

    async def add(self, text: str, *, user_id: str = "default", metadata: dict[str, Any] | None = None) -> str:
        category = str((metadata or {}).get("category", "general"))
        return self.add_sync(text, user_id=user_id, category=category, metadata=metadata)

    async def search(self, query: str, *, user_id: str = "default", limit: int = 5) -> list[MemoryRecord]:
        return self.search_sync(query, user_id=user_id, limit=limit)

    async def delete(self, memory_id: str) -> bool:
        return self.delete_sync(memory_id)
