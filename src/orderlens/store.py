"""SQLite storage module using standard library sqlite3 (no ORM)."""

import json
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np


@dataclass
class DocumentRecord:
    id: str
    title: str
    source_path: str
    file_type: str
    created_at: str
    chunk_count: int = 0


@dataclass
class ChunkRecord:
    id: str
    doc_id: str
    doc_title: str
    chunk_index: int
    heading: str
    content: str
    embedding: np.ndarray | None = None
    created_at: str = ""


@dataclass
class OrderRecord:
    id: str
    description: str
    overall_status: str
    confidence: str
    structured_fields: dict[str, Any]
    customer_view: dict[str, Any]
    engineer_view: dict[str, Any]
    checks: list[dict[str, Any]]
    created_at: str


class Store:
    """Manages SQLite tables for documents, chunks, embeddings, and orders."""

    def __init__(self, db_path: str | Path = "orderlens.db") -> None:
        self.db_path = str(db_path)
        self._init_db()

    @contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    heading TEXT NOT NULL,
                    content TEXT NOT NULL,
                    embedding BLOB,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(doc_id);

                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    overall_status TEXT NOT NULL,
                    confidence TEXT NOT NULL,
                    structured_fields TEXT NOT NULL,
                    customer_view TEXT NOT NULL,
                    engineer_view TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS check_results (
                    id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    check_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    fix TEXT NOT NULL,
                    citations TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_check_results_order ON check_results(order_id);
                """
            )

    def insert_document(self, doc_id: str, title: str, source_path: str, file_type: str) -> None:
        now = datetime.now(UTC).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, title, source_path, file_type, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    source_path=excluded.source_path,
                    file_type=excluded.file_type;
                """,
                (doc_id, title, source_path, file_type, now),
            )

    def insert_chunk(
        self,
        chunk_id: str,
        doc_id: str,
        chunk_index: int,
        heading: str,
        content: str,
        embedding: np.ndarray | None = None,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        emb_bytes = embedding.astype(np.float32).tobytes() if embedding is not None else None
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO chunks (id, doc_id, chunk_index, heading, content, embedding, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    heading=excluded.heading,
                    content=excluded.content,
                    embedding=excluded.embedding;
                """,
                (chunk_id, doc_id, chunk_index, heading, content, emb_bytes, now),
            )

    def delete_document_chunks(self, doc_id: str) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))

    def list_documents(self) -> list[DocumentRecord]:
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT d.id, d.title, d.source_path, d.file_type, d.created_at,
                       COUNT(c.id) AS chunk_count
                FROM documents d
                LEFT JOIN chunks c ON d.id = c.doc_id
                GROUP BY d.id
                ORDER BY d.title ASC;
                """
            ).fetchall()
            return [
                DocumentRecord(
                    id=row["id"],
                    title=row["title"],
                    source_path=row["source_path"],
                    file_type=row["file_type"],
                    created_at=row["created_at"],
                    chunk_count=row["chunk_count"],
                )
                for row in rows
            ]

    def get_all_chunks(self) -> list[ChunkRecord]:
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.doc_id, d.title AS doc_title, c.chunk_index, c.heading, c.content, c.embedding, c.created_at
                FROM chunks c
                JOIN documents d ON c.doc_id = d.id
                ORDER BY c.doc_id, c.chunk_index ASC;
                """
            ).fetchall()
            records: list[ChunkRecord] = []
            for row in rows:
                emb_blob = row["embedding"]
                emb_arr = np.frombuffer(emb_blob, dtype=np.float32) if emb_blob else None
                records.append(
                    ChunkRecord(
                        id=row["id"],
                        doc_id=row["doc_id"],
                        doc_title=row["doc_title"],
                        chunk_index=row["chunk_index"],
                        heading=row["heading"],
                        content=row["content"],
                        embedding=emb_arr,
                        created_at=row["created_at"],
                    )
                )
            return records

    def get_chunk(self, chunk_id: str) -> ChunkRecord | None:
        with self._get_connection() as conn:
            row = conn.execute(
                """
                SELECT c.id, c.doc_id, d.title AS doc_title, c.chunk_index, c.heading, c.content, c.embedding, c.created_at
                FROM chunks c
                JOIN documents d ON c.doc_id = d.id
                WHERE c.id = ?;
                """,
                (chunk_id,),
            ).fetchone()
            if not row:
                return None
            emb_blob = row["embedding"]
            emb_arr = np.frombuffer(emb_blob, dtype=np.float32) if emb_blob else None
            return ChunkRecord(
                id=row["id"],
                doc_id=row["doc_id"],
                doc_title=row["doc_title"],
                chunk_index=row["chunk_index"],
                heading=row["heading"],
                content=row["content"],
                embedding=emb_arr,
                created_at=row["created_at"],
            )

    def save_order_check(
        self,
        order_id: str,
        description: str,
        overall_status: str,
        confidence: str,
        structured_fields: dict[str, Any],
        customer_view: dict[str, Any],
        engineer_view: dict[str, Any],
        checks: list[dict[str, Any]],
    ) -> None:
        now = datetime.now(UTC).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO orders (id, description, overall_status, confidence, structured_fields, customer_view, engineer_view, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    description=excluded.description,
                    overall_status=excluded.overall_status,
                    confidence=excluded.confidence,
                    structured_fields=excluded.structured_fields,
                    customer_view=excluded.customer_view,
                    engineer_view=excluded.engineer_view;
                """,
                (
                    order_id,
                    description,
                    overall_status,
                    confidence,
                    json.dumps(structured_fields),
                    json.dumps(customer_view),
                    json.dumps(engineer_view),
                    now,
                ),
            )
            # Remove previous check results if any
            conn.execute("DELETE FROM check_results WHERE order_id = ?", (order_id,))
            for idx, chk in enumerate(checks):
                chk_id = f"{order_id}_{chk.get('check_type', f'chk_{idx}')}"
                conn.execute(
                    """
                    INSERT INTO check_results (id, order_id, check_type, status, message, fix, citations, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        chk_id,
                        order_id,
                        chk.get("check_type", "unknown"),
                        chk.get("status", "warning"),
                        chk.get("message", ""),
                        chk.get("fix", ""),
                        json.dumps(chk.get("citations", [])),
                        now,
                    ),
                )

    def get_order(self, order_id: str) -> OrderRecord | None:
        with self._get_connection() as conn:
            row = conn.execute(
                """
                SELECT id, description, overall_status, confidence, structured_fields, customer_view, engineer_view, created_at
                FROM orders
                WHERE id = ?;
                """,
                (order_id,),
            ).fetchone()
            if not row:
                return None

            check_rows = conn.execute(
                """
                SELECT id, check_type, status, message, fix, citations, created_at
                FROM check_results
                WHERE order_id = ?
                ORDER BY rowid ASC;
                """,
                (order_id,),
            ).fetchall()

            checks = [
                {
                    "id": c["id"],
                    "check_type": c["check_type"],
                    "status": c["status"],
                    "message": c["message"],
                    "fix": c["fix"],
                    "citations": json.loads(c["citations"]),
                    "created_at": c["created_at"],
                }
                for c in check_rows
            ]

            return OrderRecord(
                id=row["id"],
                description=row["description"],
                overall_status=row["overall_status"],
                confidence=row["confidence"],
                structured_fields=json.loads(row["structured_fields"]),
                customer_view=json.loads(row["customer_view"]),
                engineer_view=json.loads(row["engineer_view"]),
                checks=checks,
                created_at=row["created_at"],
            )
