from configs.database import DATABASE
from core import sqlite3
from core.paths import get_database_path

_connection = None


def get_connection():
    global _connection

    if _connection is not None:
        return _connection

    engine = DATABASE.get("ENGINE", "sqlite").lower()

    if engine == "sqlite":
        _connection = _connect_sqlite()
    elif engine == "mysql":
        _connection = _connect_mysql()
    else:
        raise RuntimeError(f"Unsupported database engine: {engine}")

    return _connection


def close_connection():
    global _connection
    if _connection is not None:
        _connection.close()
        _connection = None


def _ensure_default_schema(conn: sqlite3.Connection):
    """Garante que a tabela base 'users' exista mesmo em instalações novas sem CLI fleting."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            password TEXT NOT NULL,
            system_name TEXT NOT NULL
        )
        """
    )
    conn.commit()


# =========================
# SQLITE
# =========================
def _connect_sqlite():
    cfg = DATABASE.get("SQLITE", {})
    path_cfg = cfg.get("PATH", "data/fleting.db")
    db_path = get_database_path(path_cfg)

    conn = sqlite3.connect(db_path, check_same_thread=False)
    _ensure_default_schema(conn)
    return conn


# =========================
# MYSQL
# =========================
def _connect_mysql():
    raise RuntimeError(
        "MySQL support is currently disabled. Configure ENGINE='sqlite' in configs/database.py."
    )
