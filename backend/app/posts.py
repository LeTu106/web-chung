"""Tin doanh nghiệp và nhận định thị trường do chủ trang tự viết."""

import re
from datetime import date, datetime
from pathlib import Path as File
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from psycopg import Connection
from pydantic import AwareDatetime, BaseModel, Field, field_validator

from .config import VN

SCHEMA = File(__file__).with_name("posts.sql").read_text(encoding="utf-8")
SYMBOL = re.compile(r"[A-Z0-9]{3,10}")
COLUMNS = "id, kind, status, title, symbols, market_day, source_name, source_url, data_at, created_at, updated_at, published_at"

Kind = Literal["company", "market"]
Status = Literal["draft", "published"]
PostId = Annotated[int, Path(ge=1, le=2**31 - 1)]


def init(conn: Connection) -> None:
    conn.execute("SELECT pg_advisory_xact_lock(7002)")
    conn.execute(SCHEMA)
    conn.commit()


class Post(BaseModel):
    kind: Kind
    status: Status = "draft"
    title: str = Field(max_length=200)
    body: str = Field(default="", max_length=50_000)
    symbols: list[str] = Field(default=[], max_length=20)
    market_day: date | None = None
    source_name: str = Field(default="", max_length=300)
    source_url: str = Field(default="", max_length=1000)
    data_at: AwareDatetime | None = None

    @field_validator("title", "body", "source_name", "source_url")
    @classmethod
    def clean(cls, v: str) -> str:
        return v.replace("\x00", "").strip()


def is_web_link(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


def check(p: Post) -> Post:
    """Bản nháp chỉ cần tiêu đề. Bài đăng phải đủ nguồn và thời điểm của số liệu."""

    def need(ok: object, message: str) -> None:
        if not ok:
            raise HTTPException(422, message)

    need(p.title, "Cần có tiêu đề")
    p.symbols = list(dict.fromkeys(s.strip().upper() for s in p.symbols if s.strip()))
    for s in p.symbols:
        need(SYMBOL.fullmatch(s), f"Mã “{s[:20]}” không đúng dạng. Mã gồm 3 đến 10 chữ cái hoặc chữ số")
    need(not p.source_url or is_web_link(p.source_url), "Liên kết nguồn phải bắt đầu bằng http:// hoặc https://")
    if p.kind == "company":
        p.market_day = None
    if p.status == "published":
        need(p.body, "Cần có nội dung trước khi đăng")
        need(p.kind != "company" or p.symbols, "Tin doanh nghiệp cần ít nhất một mã cổ phiếu")
        need(p.kind != "market" or p.market_day, "Nhận định cần có ngày giao dịch")
        need(p.source_name, "Cần ghi nguồn trước khi đăng")
        need(p.data_at, "Cần ghi thời điểm của số liệu trước khi đăng")
        need(p.data_at <= datetime.now(VN), "Thời điểm của số liệu không thể ở tương lai")
    return p


def make_router(owner) -> APIRouter:
    router = APIRouter(prefix="/api/posts", dependencies=[Depends(owner)])

    def posts_conn(request: Request):
        with request.app.state.posts_pool.connection() as conn:
            yield conn

    Conn = Annotated[Connection, Depends(posts_conn)]

    def found(row):
        if not row:
            raise HTTPException(404, "Không tìm thấy bài này")
        return row

    @router.get("")
    def listing(
        conn: Conn, status: Status = "published", kind: Kind | None = None,
        symbol: Annotated[str | None, Query(max_length=10)] = None,
        q: Annotated[str, Query(max_length=100)] = "", limit: Annotated[int, Query(ge=1, le=500)] = 30,
    ):
        where, params = ["status = %s"], [status]
        if kind:
            where.append("kind = %s")
            params.append(kind)
        if symbol:
            where.append("%s = ANY(symbols)")
            params.append(symbol.replace("\x00", "").upper())
        if text := q.replace("\x00", "").strip():
            where.append("(strpos(lower(title), lower(%s)) > 0 OR strpos(lower(body), lower(%s)) > 0 OR upper(%s) = ANY(symbols))")
            params += [text] * 3
        rows = conn.execute(
            f"""SELECT {COLUMNS}, left(body, 400) AS excerpt FROM posts WHERE {" AND ".join(where)}
                ORDER BY coalesce(published_at, updated_at) DESC, id DESC LIMIT %s""",
            [*params, limit + 1],
        ).fetchall()
        return {"rows": rows[:limit], "more": len(rows) > limit}

    @router.get("/{post_id}")
    def one(post_id: PostId, conn: Conn, request: Request):
        row = found(conn.execute(f"SELECT {COLUMNS}, body FROM posts WHERE id=%s", (post_id,)).fetchone())
        # Mã chưa có trong bảng giá vẫn được ghi vào bài, chỉ là không có liên kết.
        with request.app.state.pool.connection() as main:
            known = main.execute("SELECT symbol FROM securities WHERE symbol = ANY(%s)", (row["symbols"],)).fetchall()
        return {**row, "known_symbols": [r["symbol"] for r in known]}

    @router.post("")
    def create(body: Post, conn: Conn):
        return conn.execute(
            """INSERT INTO posts (kind, status, title, body, symbols, market_day, source_name, source_url, data_at, published_at)
               VALUES (%(kind)s, %(status)s, %(title)s, %(body)s, %(symbols)s, %(market_day)s, %(source_name)s, %(source_url)s,
                       %(data_at)s, CASE WHEN %(status)s = 'published' THEN now() END) RETURNING id""",
            check(body).model_dump(),
        ).fetchone()

    @router.put("/{post_id}")
    def update(post_id: PostId, body: Post, conn: Conn):
        """Sửa bài đã đăng thì giữ giờ đăng cũ. Gỡ về nháp rồi đăng lại thì tính giờ đăng mới."""
        return found(conn.execute(
            """UPDATE posts SET kind=%(kind)s, status=%(status)s, title=%(title)s, body=%(body)s, symbols=%(symbols)s,
                      market_day=%(market_day)s, source_name=%(source_name)s, source_url=%(source_url)s, data_at=%(data_at)s,
                      updated_at=now(), published_at=CASE WHEN %(status)s = 'published' THEN coalesce(published_at, now()) END
               WHERE id=%(id)s RETURNING id""",
            {**check(body).model_dump(), "id": post_id},
        ).fetchone())

    @router.delete("/{post_id}")
    def delete(post_id: PostId, conn: Conn):
        found(conn.execute("DELETE FROM posts WHERE id=%s RETURNING id", (post_id,)).fetchone())
        return {"ok": True}

    return router
