"""数据库模块：基于 SQLite 标准库封装，管理对话与知识库元数据。

表结构：
- conversations  对话会话
- messages       会话内的消息（含来源标注）
- documents      已上传的课程文档
- message_feedback 回答质量反馈
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import List, Dict, Optional, Iterator

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role            TEXT NOT NULL,
    content         TEXT NOT NULL,
    sources         TEXT,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS documents (
    id          TEXT PRIMARY KEY,
    filename    TEXT NOT NULL,
    chunk_count INTEGER NOT NULL,
    size        INTEGER NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS message_feedback (
    message_id INTEGER PRIMARY KEY,
    value      TEXT NOT NULL CHECK (value IN ('helpful', 'needs_work')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
);
"""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def _conn() -> Iterator[sqlite3.Connection]:
    """每个操作使用独立连接，用完即关闭，避免连接泄漏。"""
    config.ensure_dirs()
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _conn() as conn:
        conn.executescript(_SCHEMA)


# ---------------------------------------------------------------------------
# 对话
# ---------------------------------------------------------------------------
def create_conversation(title: str) -> str:
    cid = uuid.uuid4().hex
    with _conn() as conn:
        conn.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (cid, title, _now(), _now()),
        )
    return cid


def list_conversations() -> List[Dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM conversations ORDER BY updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def delete_conversation(cid: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (cid,))
        conn.execute("DELETE FROM conversations WHERE id = ?", (cid,))


def add_message(cid: str, role: str, content: str, sources: Optional[List] = None) -> int:
    with _conn() as conn:
        cursor = conn.execute(
            "INSERT INTO messages (conversation_id, role, content, sources, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (cid, role, content, json.dumps(sources or [], ensure_ascii=False), _now()),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (_now(), cid))
        return int(cursor.lastrowid)


def get_messages(cid: str) -> List[Dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT m.*, f.value AS feedback FROM messages m "
            "LEFT JOIN message_feedback f ON f.message_id = m.id "
            "WHERE m.conversation_id = ? ORDER BY m.id ASC", (cid,)).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources"]) if d["sources"] else []
        result.append(d)
    return result


def add_feedback(message_id: int, value: str) -> None:
    if value not in {"helpful", "needs_work"}:
        raise ValueError("无效的反馈类型")
    with _conn() as conn:
        exists = conn.execute("SELECT 1 FROM messages WHERE id = ? AND role = 'assistant'", (message_id,)).fetchone()
        if exists is None:
            raise ValueError("可评价的回答不存在")
        conn.execute(
            "INSERT INTO message_feedback (message_id, value, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(message_id) DO UPDATE SET value = excluded.value, created_at = excluded.created_at",
            (message_id, value, _now()),
        )


def get_feedback_summary() -> Dict[str, int]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT value, COUNT(*) AS total FROM message_feedback GROUP BY value"
        ).fetchall()
    summary = {"helpful": 0, "needs_work": 0}
    for row in rows:
        summary[row["value"]] = row["total"]
    return summary


def conversation_exists(cid: str) -> bool:
    with _conn() as conn:
        row = conn.execute("SELECT 1 FROM conversations WHERE id = ?", (cid,)).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# 知识库文档
# ---------------------------------------------------------------------------
def add_document(filename: str, chunk_count: int, size: int) -> str:
    did = uuid.uuid4().hex
    with _conn() as conn:
        conn.execute(
            "INSERT INTO documents (id, filename, chunk_count, size, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (did, filename, chunk_count, size, _now()),
        )
    return did


def set_document_chunk_count(did: str, count: int) -> None:
    with _conn() as conn:
        conn.execute("UPDATE documents SET chunk_count = ? WHERE id = ?", (count, did))


def list_documents() -> List[Dict]:
    with _conn() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def delete_document(did: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (did,))


def get_document(did: str) -> Optional[Dict]:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (did,)).fetchone()
    return dict(row) if row else None


def save_exchange(cid, question, answer, sources):
    """同一事务保存完整问答，失败或中断时不留下半轮历史。"""
    with _conn() as conn:
        if cid is None:
            cid = uuid.uuid4().hex
            conn.execute("INSERT INTO conversations VALUES (?, ?, ?, ?)",
                         (cid, question[:20], _now(), _now()))
        conn.execute("INSERT INTO messages (conversation_id, role, content, sources, created_at) VALUES (?, ?, ?, ?, ?)",
                     (cid, "user", question, "[]", _now()))
        cursor = conn.execute("INSERT INTO messages (conversation_id, role, content, sources, created_at) VALUES (?, ?, ?, ?, ?)",
                              (cid, "assistant", answer, json.dumps(sources, ensure_ascii=False), _now()))
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (_now(), cid))
        return cid, cursor.lastrowid
