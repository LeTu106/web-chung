"""Kết nối PostgreSQL và khởi tạo bảng."""

from pathlib import Path

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")


class WrongDataMode(RuntimeError):
    pass


def make_pool(url: str) -> ConnectionPool:
    pool = ConnectionPool(url, min_size=1, max_size=5, open=True, kwargs={"row_factory": dict_row})
    pool.wait(timeout=60)
    return pool


def init(conn: Connection, data_mode: str) -> None:
    """Tạo bảng và khóa cơ sở dữ liệu vào một chế độ, để số mẫu không bao giờ lẫn số thật."""
    conn.execute("SELECT pg_advisory_xact_lock(7001)")
    conn.execute(SCHEMA)
    conn.execute(
        "INSERT INTO meta VALUES ('data_mode', %s) ON CONFLICT DO NOTHING", (data_mode,)
    )
    stored = conn.execute("SELECT value FROM meta WHERE key = 'data_mode'").fetchone()["value"]
    if stored != data_mode:
        raise WrongDataMode(
            f"Cơ sở dữ liệu đang chứa dữ liệu '{stored}' nhưng DATA_MODE là '{data_mode}'. "
            "Hãy dùng cơ sở dữ liệu khác, không trộn dữ liệu mẫu với dữ liệu thật."
        )
    conn.commit()


def set_meta(conn: Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
        (key, value),
    )


def get_meta(conn: Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = %s", (key,)).fetchone()
    return row["value"] if row else None
