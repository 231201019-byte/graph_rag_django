"""
SQLite repository for gallery document cards.
"""

import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from confs import config


logger = logging.getLogger(__name__)


_CREATE_DOCUMENT_CARDS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS document_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    short_description TEXT,
    source TEXT,
    content_hash TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
)
"""

_CREATE_CONTENT_HASH_UNIQUE_INDEX_SQL = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_document_cards_content_hash_unique
ON document_cards(content_hash)
WHERE content_hash IS NOT NULL
"""

_CREATE_TITLE_SOURCE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_document_cards_title_source
ON document_cards(title, source)
"""

_INSERT_DOCUMENT_CARD_SQL = """
INSERT INTO document_cards (
    title,
    short_description,
    source,
    content_hash,
    status
) VALUES (?, ?, ?, ?, ?)
"""

_SELECT_DOCUMENT_CARD_BY_ID_SQL = """
SELECT
    id,
    title,
    short_description,
    source,
    status
FROM document_cards
WHERE id = ?
"""

_SELECT_DOCUMENT_CARDS_SQL = """
SELECT
    id,
    title,
    short_description,
    source,
    status
FROM document_cards
ORDER BY id DESC
LIMIT ? OFFSET ?
"""

_SELECT_DOCUMENT_CARDS_COUNT_SQL = """
SELECT COUNT(*) AS total
FROM document_cards
"""

_SELECT_DOCUMENT_CARD_BY_CONTENT_HASH_SQL = """
SELECT
    id,
    title,
    short_description,
    source,
    status
FROM document_cards
WHERE content_hash = ?
LIMIT 1
"""

_SELECT_DOCUMENT_CARD_BY_TITLE_SOURCE_SQL = """
SELECT
    id,
    title,
    short_description,
    source,
    status
FROM document_cards
WHERE lower(trim(title)) = lower(trim(?))
    AND lower(trim(coalesce(source, ''))) = lower(trim(coalesce(?, '')))
ORDER BY id DESC
LIMIT 1
"""

_UPDATE_DOCUMENT_CARD_CONTENT_HASH_SQL = """
UPDATE document_cards
SET content_hash = ?
WHERE id = ?
    AND (content_hash IS NULL OR trim(content_hash) = '')
"""

_UPDATABLE_FIELDS = {
    "title",
    "short_description",
    "source",
    "status",
}

_VALID_STATUSES = {"verified", "pending", "draft"}


class GalleryRepository:
    """Repository for universal gallery document cards stored in SQLite."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        """Initialize repository and ensure schema exists."""
        self._db_path = self._resolve_db_path(db_path or config.GALLERY_DB_PATH)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    @staticmethod
    def _resolve_db_path(raw_path: str) -> Path:
        """Resolve database file path for runtime usage."""
        path = Path(raw_path).expanduser()
        if path.is_absolute():
            return path
        return (Path.cwd() / path).resolve()

    def _connect(self) -> sqlite3.Connection:
        """Open SQLite connection with Row factory."""
        connection = sqlite3.connect(str(self._db_path))
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        """Create cards table and indexes when they do not exist."""
        with self._connect() as connection:
            connection.execute(_CREATE_DOCUMENT_CARDS_TABLE_SQL)

            table_info = connection.execute(
                "PRAGMA table_info(document_cards)"
            ).fetchall()
            columns = {str(row["name"]).strip().lower() for row in table_info}
            if "content_hash" not in columns:
                connection.execute(
                    "ALTER TABLE document_cards ADD COLUMN content_hash TEXT"
                )

            connection.execute(_CREATE_CONTENT_HASH_UNIQUE_INDEX_SQL)
            connection.execute(_CREATE_TITLE_SOURCE_INDEX_SQL)
            connection.commit()

    @staticmethod
    def _clean_optional_text(value: Any) -> Optional[str]:
        """Normalize optional text fields."""
        cleaned = str(value or "").strip()
        return cleaned or None

    @staticmethod
    def _normalize_status(value: Any) -> str:
        """Normalize status to one of supported enum values."""
        status = str(value or "").strip().lower()
        if status in _VALID_STATUSES:
            return status
        return "pending"

    @staticmethod
    def _build_filters_clause(search: Optional[str]) -> Tuple[str, List[Any]]:
        """Build SQL WHERE clause and ordered parameters for list queries."""
        safe_search = str(search or "").strip().lower()
        if not safe_search:
            return "", []

        pattern = f"%{safe_search}%"
        return (
            " WHERE ("
            "lower(title) LIKE ? "
            "OR lower(coalesce(short_description, '')) LIKE ? "
            "OR lower(coalesce(source, '')) LIKE ?"
            ")",
            [pattern, pattern, pattern],
        )

    def add_document_card(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Insert one document card and return stored row."""
        title = self._clean_optional_text(card.get("title"))
        if not title:
            raise ValueError("title is required")

        params = (
            title,
            self._clean_optional_text(card.get("short_description")),
            self._clean_optional_text(card.get("source")),
            self._clean_optional_text(card.get("content_hash")),
            self._normalize_status(card.get("status")),
        )

        content_hash = params[3]

        with self._connect() as connection:
            try:
                cursor = connection.execute(_INSERT_DOCUMENT_CARD_SQL, params)
                connection.commit()
                card_id = int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                if content_hash:
                    existing = connection.execute(
                        _SELECT_DOCUMENT_CARD_BY_CONTENT_HASH_SQL,
                        (content_hash,),
                    ).fetchone()
                    if existing is not None:
                        return dict(existing)
                raise

            row = connection.execute(
                _SELECT_DOCUMENT_CARD_BY_ID_SQL,
                (card_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Failed to load inserted document card")

            return dict(row)

    def get_document_card_by_content_hash(
        self,
        content_hash: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Return one document card by content hash, if present."""
        safe_hash = self._clean_optional_text(content_hash)
        if not safe_hash:
            return None

        with self._connect() as connection:
            row = connection.execute(
                _SELECT_DOCUMENT_CARD_BY_CONTENT_HASH_SQL,
                (safe_hash,),
            ).fetchone()
            if row is None:
                return None
            return dict(row)

    def get_document_card_by_title_and_source(
        self,
        title: Optional[str],
        source: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Return latest card matching title and source pair."""
        safe_title = self._clean_optional_text(title)
        if not safe_title:
            return None

        safe_source = self._clean_optional_text(source) or ""

        with self._connect() as connection:
            row = connection.execute(
                _SELECT_DOCUMENT_CARD_BY_TITLE_SOURCE_SQL,
                (safe_title, safe_source),
            ).fetchone()
            if row is None:
                return None
            return dict(row)

    def set_content_hash_if_missing(
        self,
        card_id: Any,
        content_hash: Optional[str],
    ) -> None:
        """Bind content hash to an existing row when hash is missing."""
        safe_hash = self._clean_optional_text(content_hash)
        if not safe_hash:
            return

        try:
            safe_card_id = int(card_id)
        except (TypeError, ValueError):
            return

        with self._connect() as connection:
            connection.execute(
                _UPDATE_DOCUMENT_CARD_CONTENT_HASH_SQL,
                (safe_hash, safe_card_id),
            )
            connection.commit()

    def get_document_card(self, card_id: Any) -> Optional[Dict[str, Any]]:
        """Return document card by id or None when card is missing."""
        try:
            safe_id = int(card_id)
        except (TypeError, ValueError):
            return None

        with self._connect() as connection:
            row = connection.execute(
                _SELECT_DOCUMENT_CARD_BY_ID_SQL,
                (safe_id,),
            ).fetchone()
            if row is None:
                return None
            return dict(row)

    def count_document_cards(self, search: Optional[str] = None) -> int:
        """Return total number of cards with optional text filter."""
        where_clause, params = self._build_filters_clause(search=search)
        query = f"{_SELECT_DOCUMENT_CARDS_COUNT_SQL}{where_clause}"

        with self._connect() as connection:
            row = connection.execute(query, tuple(params)).fetchone()
            if row is None:
                return 0
            return int(row["total"] or 0)

    def list_document_cards(
        self,
        limit: int = 100,
        offset: int = 0,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Return paginated gallery cards list."""
        safe_limit = max(1, min(int(limit), 500))
        safe_offset = max(0, int(offset))

        where_clause, params = self._build_filters_clause(search=search)
        query = _SELECT_DOCUMENT_CARDS_SQL.replace(
            "ORDER BY",
            f"{where_clause} ORDER BY",
        )
        params.extend([safe_limit, safe_offset])

        with self._connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
            return [dict(row) for row in rows]

    def update_document_card(
        self,
        card_id: Any,
        updates: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Update one document card and return updated row."""
        try:
            safe_id = int(card_id)
        except (TypeError, ValueError):
            return None

        normalized_updates: Dict[str, Any] = {}
        for key, value in updates.items():
            if key not in _UPDATABLE_FIELDS:
                continue
            if key == "title":
                title = self._clean_optional_text(value)
                if not title:
                    continue
                normalized_updates[key] = title
            elif key == "status":
                normalized_updates[key] = self._normalize_status(value)
            else:
                normalized_updates[key] = self._clean_optional_text(value)

        if not normalized_updates:
            return self.get_document_card(safe_id)

        set_clauses = [f"{field} = ?" for field in normalized_updates]
        set_clauses.append("updated_at = CURRENT_TIMESTAMP")
        params: List[Any] = [*normalized_updates.values(), safe_id]
        query = f"UPDATE document_cards SET {', '.join(set_clauses)} WHERE id = ?"

        with self._connect() as connection:
            cursor = connection.execute(query, tuple(params))
            connection.commit()
            if cursor.rowcount == 0:
                return None

            row = connection.execute(
                _SELECT_DOCUMENT_CARD_BY_ID_SQL,
                (safe_id,),
            ).fetchone()
            if row is None:
                return None
            return dict(row)
