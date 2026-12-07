from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

MAX_MEMORY_CHARACTERS = 1_200
MAX_CONVERSATION_SUMMARIES = 20
MAX_RELEVANT_ENTRIES = 5
MAX_RELEVANT_SUMMARIES = 3

SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b[A-Z0-9_]*(?:API[_-]?KEY|ACCESS[_-]?TOKEN|AUTH[_-]?TOKEN|"
        r"PASSWORD|SECRET|PRIVATE[_-]?KEY|CREDENTIAL)[A-Z0-9_]*\b"
        r"\s*[:=]\s*(['\"]?)([^\s,'\"#]{8,})"
    ),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9_-]{16,}|"
               r"AIza[A-Za-z0-9_-]{20,})\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)
WORD_PATTERN = re.compile(r"[a-z0-9_]{3,}", re.IGNORECASE)


@dataclass(frozen=True)
class MemoryEntry:
    id: int
    content: str
    created_at: str


@dataclass(frozen=True)
class ConversationSummary:
    id: int
    content: str
    created_at: str


def validate_memory_content(content: str) -> str:
    normalized = content.strip()
    if not normalized:
        raise ValueError("Memory content cannot be empty.")
    if len(normalized) > MAX_MEMORY_CHARACTERS:
        raise ValueError(
            f"Memory content cannot exceed {MAX_MEMORY_CHARACTERS} characters."
        )
    if "\x00" in normalized:
        raise ValueError("Memory content cannot contain null characters.")
    if any(pattern.search(normalized) for pattern in SECRET_PATTERNS):
        raise ValueError(
            "Memory content appears to contain a secret or credential; it was not saved."
        )
    return normalized


class ProjectMemoryStore:
    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()
        self.database_path = self.workspace_root / "memory" / "project_memory.db"

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_database = self.database_path.resolve()
        resolved_database.relative_to(self.workspace_root)
        connection = sqlite3.connect(resolved_database)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS project_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        return connection

    def add(self, content: str) -> MemoryEntry:
        normalized = validate_memory_content(content)
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO project_memories (content, created_at)
                VALUES (?, ?)
                ON CONFLICT(content) DO NOTHING
                """,
                (normalized, created_at),
            )
            row = connection.execute(
                "SELECT id, content, created_at FROM project_memories WHERE content = ?",
                (normalized,),
            ).fetchone()
        if row is None:
            raise RuntimeError("The project memory could not be saved.")
        return MemoryEntry(*row)

    def relevant(self, query: str, limit: int = MAX_RELEVANT_ENTRIES) -> list[MemoryEntry]:
        if not 1 <= limit <= MAX_RELEVANT_ENTRIES:
            raise ValueError("Relevant memory limit is out of range.")
        query_words = set(WORD_PATTERN.findall(query.lower()))
        if not query_words:
            return []
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, content, created_at FROM project_memories "
                "ORDER BY id DESC LIMIT 500"
            ).fetchall()
        scored = []
        for row in rows:
            entry = MemoryEntry(*row)
            overlap = len(query_words & set(WORD_PATTERN.findall(entry.content.lower())))
            if overlap:
                scored.append((overlap, entry))
        scored.sort(key=lambda item: (item[0], item[1].id), reverse=True)
        return [entry for _, entry in scored[:limit]]

    def add_conversation_summary(self, content: str) -> ConversationSummary:
        normalized = validate_memory_content(content)
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO conversation_summaries (content, created_at) VALUES (?, ?)",
                (normalized, created_at),
            )
            summary_id = cursor.lastrowid
            connection.execute(
                """
                DELETE FROM conversation_summaries
                WHERE id NOT IN (
                    SELECT id FROM conversation_summaries
                    ORDER BY id DESC LIMIT ?
                )
                """,
                (MAX_CONVERSATION_SUMMARIES,),
            )
            row = connection.execute(
                "SELECT id, content, created_at FROM conversation_summaries WHERE id = ?",
                (summary_id,),
            ).fetchone()
        if row is None:
            raise RuntimeError("The conversation summary could not be saved.")
        return ConversationSummary(*row)

    def relevant_conversation_summaries(
        self, query: str, limit: int = MAX_RELEVANT_SUMMARIES
    ) -> list[ConversationSummary]:
        if not 1 <= limit <= MAX_RELEVANT_SUMMARIES:
            raise ValueError("Relevant summary limit is out of range.")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, content, created_at FROM conversation_summaries "
                "ORDER BY id DESC LIMIT 20"
            ).fetchall()
        summaries = [ConversationSummary(*row) for row in rows]
        query_words = set(WORD_PATTERN.findall(query.lower()))
        scored = []
        for summary in summaries:
            overlap = len(query_words & set(WORD_PATTERN.findall(summary.content.lower())))
            if overlap:
                scored.append((overlap, summary))
        if not scored:
            return summaries[:1]
        scored.sort(key=lambda item: (item[0], item[1].id), reverse=True)
        return [summary for _, summary in scored[:limit]]
