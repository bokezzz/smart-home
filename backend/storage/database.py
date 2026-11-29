"""SQLite 数据库连接与初始化工具（R02，归属：组员 1）。

统一开启外键约束、WAL 并发日志模式与忙等待超时，避免并发上报与控制锁库。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"


def resolve_sqlite_path(database_url: str) -> str:
    """将 sqlite:///... URL 转换为 sqlite3 可直接打开的路径或 :memory:。"""
    if database_url == "sqlite:///:memory:":
        return ":memory:"
    prefix = "sqlite:///"
    if database_url.startswith(prefix):
        return database_url[len(prefix) :]
    return database_url


def create_sqlite_connection(database_url: str) -> sqlite3.Connection:
    """创建并配置启用外键、WAL 与 busy_timeout 的 SQLite 连接。"""
    db_path = resolve_sqlite_path(database_url)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def init_database(conn: sqlite3.Connection, schema_path: Path = SCHEMA_PATH) -> None:
    """按 sql/schema.sql 初始化表结构与索引。"""
    if schema_path.exists():
        conn.executescript(schema_path.read_text(encoding="utf-8"))
        conn.commit()
