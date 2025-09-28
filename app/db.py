import secrets
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data.db"


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[k] for k in row.keys()}


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS configs (
                id TEXT PRIMARY KEY,
                name TEXT,
                api_url TEXT NOT NULL,
                api_key TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                slug TEXT NOT NULL UNIQUE,
                model_id TEXT NOT NULL UNIQUE,
                proxy_api_key TEXT NOT NULL UNIQUE
            );
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_configs_created_at ON configs(created_at DESC);
            """
        )
        connection.commit()


def _generate_ids() -> Dict[str, str]:
    uid = uuid.uuid4().hex
    slug = uid[:8]
    model_id = f"stackai-{slug}"
    proxy_api_key = "sk-proxy-" + secrets.token_urlsafe(24)
    return {"id": uid, "slug": slug, "model_id": model_id, "proxy_api_key": proxy_api_key}


def create_config(api_url: str, api_key: str, name: Optional[str] = None) -> Dict[str, Any]:
    now = int(time.time())
    ids = _generate_ids()
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO configs (id, name, api_url, api_key, created_at, slug, model_id, proxy_api_key)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ids["id"],
                name,
                api_url,
                api_key,
                now,
                ids["slug"],
                ids["model_id"],
                ids["proxy_api_key"],
            ),
        )
        connection.commit()
    return get_config_by_id(ids["id"])  # type: ignore[return-value]


def list_configs() -> List[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM configs ORDER BY created_at DESC")
        rows = cursor.fetchall()
        return [_row_to_dict(row) for row in rows]


def get_config_by_id(config_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM configs WHERE id = ?", (config_id,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None


def get_config_by_model_id(model_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM configs WHERE model_id = ?", (model_id,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None


def get_config_by_proxy_key(proxy_key: str) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM configs WHERE proxy_api_key = ?", (proxy_key,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None


def delete_config(config_id: str) -> None:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM configs WHERE id = ?", (config_id,))
        connection.commit()
