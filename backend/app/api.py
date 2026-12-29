"""API cho giao diện web. Mọi đường dẫn dữ liệu đều cần đăng nhập."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from . import auth, commodities, db, ingest, posts
from .config import VN, Settings
from .worker import in_session

STALE_SECONDS = 120
SCREEN_FIELDS = tuple(m for m in ingest.METRICS if m not in ("price", "market_cap"))


class Login(BaseModel):
    password: str = Field(max_length=200)


class Criterion(BaseModel):
    field: Literal[SCREEN_FIELDS]  # type: ignore[valid-type]
    min: float | None = None
    max: float | None = None


class Screen(BaseModel):
    criteria: list[Criterion] = Field(default=[], max_length=30)
    boards: list[Literal["PRIME", "STANDARD", "HOSE", "HNX", "UPCOM"]] = []


class SavedFilter(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    criteria: Screen


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or Settings()
    if len(s.session_secret) < 32 or ":" not in s.password_hash:
        raise RuntimeError("Thiếu SESSION_SECRET hoặc APP_PASSWORD_HASH. Hãy chạy cai-dat.sh trước.")
    throttle = auth.Throttle()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.pool = db.make_pool(s.database_url)
        with app.state.pool.connection() as conn:
            db.init(conn, s.data_mode)
        shared = s.posts_database_url in ("", s.database_url)
        app.state.posts_pool = app.state.pool if shared else db.make_pool(s.posts_database_url)
        with app.state.posts_pool.connection() as conn:
            posts.init(conn)
            commodities.init(conn)
        yield
        app.state.pool.close()
        if not shared:
            app.state.posts_pool.close()

    app = FastAPI(title="web-chung", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    def signed_in(request: Request) -> bool:
        return auth.valid_session(s.session_secret, request.cookies.get(auth.COOKIE))

    def conn_dep(request: Request):
        with request.app.state.pool.connection() as conn:
            yield conn

    Conn = Annotated[db.Connection, Depends(conn_dep)]

    def owner(request: Request) -> None:
        if not signed_in(request):
            raise HTTPException(401, "Cần đăng nhập")

    def allowed_sources(request: Request, conn: Conn) -> list[str]:
        """Cổng kiểm soát quyền hiển thị.

        Chủ sở hữu xem được mọi nguồn. Người khác chỉ xem nguồn có public_display. Bản riêng hiện
        chưa cho ai khác vào, nên nhánh thứ hai chưa được mở ra ngoài.
        """
        owner(request)
        return [r["code"] for r in conn.execute("SELECT code FROM sources")]

    Allowed = Annotated[list[str], Depends(allowed_sources)]

    @app.post("/api/login")
    def login(body: Login, response: Response):
        if throttle.blocked():
            raise HTTPException(429, "Sai mật khẩu quá nhiều lần. Thử lại sau 5 phút.")
        if not auth.check_password(body.password, s.password_hash):
            throttle.fail()
            raise HTTPException(401, "Sai mật khẩu")
        response.set_cookie(
            auth.COOKIE, auth.new_session(s.session_secret), max_age=auth.SESSION_SECONDS,
            httponly=True, samesite="strict", secure=s.cookie_secure,
        )
        return {"ok": True}

    @app.post("/api/logout")
    def logout(response: Response):
        response.delete_cookie(auth.COOKIE)
        return {"ok": True}

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/status")
    def status(conn: Conn, allowed: Allowed):
        t = datetime.now(VN)
        last = conn.execute("SELECT max(updated_at) AS t FROM quotes WHERE price IS NOT NULL").fetchone()["t"]
        live = in_session(t) or s.data_mode == "sample"
        sources = conn.execute(
            "SELECT code, name, url, is_sample, public_display FROM sources WHERE code=ANY(%s) ORDER BY code", (allowed,)
        ).fetchall()
        return {
            "data_mode": s.data_mode, "now": t, "in_session": in_session(t), "quotes_at": last,
            "stale": live and (last is None or (t - last).total_seconds() > STALE_SECONDS),
            "synced_day": conn.execute("SELECT max(day) AS d FROM daily_bars").fetchone()["d"],
            "has_financials": conn.execute("SELECT EXISTS (SELECT 1 FROM financials) AS x").fetchone()["x"],
            "sources": sources,
        }

    @app.get("/api/board")
    def board(conn: Conn, allowed: Allowed):
        rows = conn.execute(
            """SELECT s.symbol, s.name, l.board, l.segment, q.day, q.ref::float8, q.ceiling::float8, q.floor::float8,
                      q.price::float8, q.volume, q.value::float8, q.foreign_buy_value::float8,
                      q.foreign_sell_value::float8, q.source, q.updated_at, (w.symbol IS NOT NULL) AS watched
               FROM securities s JOIN listings l ON l.symbol=s.symbol AND l.valid_to IS NULL
               LEFT JOIN quotes q ON q.symbol=s.symbol AND q.source=ANY(%s)
               LEFT JOIN watchlist w ON w.symbol=s.symbol
               WHERE s.source=ANY(%s) ORDER BY s.symbol""",
            (allowed, allowed),
        ).fetchall()
        return {"rows": rows}

    @app.get("/api/stocks/{symbol}")
    def stock(symbol: str, conn: Conn, allowed: Allowed):
        symbol = symbol.upper()
        info = conn.execute(
            """SELECT s.symbol, s.name, s.industry, s.listed_shares::float8, s.is_bank, s.source, s.updated_at,
                      l.board, l.segment, (w.symbol IS NOT NULL) AS watched
               FROM securities s JOIN listings l ON l.symbol=s.symbol AND l.valid_to IS NULL
               LEFT JOIN watchlist w ON w.symbol=s.symbol WHERE s.symbol=%s AND s.source=ANY(%s)""",
            (symbol, allowed),
        ).fetchone()
        if not info:
            raise HTTPException(404, "Không tìm thấy mã này")
        since = datetime.now(VN).date() - timedelta(days=365 * s.history_years + 2)
        quote = conn.execute(
            """SELECT day, ref::float8, ceiling::float8, floor::float8, price::float8, volume, value::float8,
                      foreign_buy_value::float8, foreign_sell_value::float8, source, updated_at
               FROM quotes WHERE symbol=%s AND source=ANY(%s)""", (symbol, allowed)
        ).fetchone()
        bars = ingest.adjusted_bars(conn, [symbol], since, allowed).get(symbol, [])
        ex_today = quote and conn.execute(
            "SELECT 1 FROM corporate_actions WHERE symbol=%s AND exright_date=%s", (symbol, quote["day"])
        ).fetchone()
        bars = ingest.with_today(bars, quote, bool(ex_today), info["board"])
        columns = ", ".join(f"{c}::float8" for c in ingest.METRICS)
        return {
            "info": info, "quote": quote,
            "metrics": conn.execute(
                f"SELECT {columns}, period, sources, price_at, updated_at FROM metrics WHERE symbol=%s AND sources <@ %s",
                (symbol, allowed),
            ).fetchone(),
            "bars": [
                {"time": b.day, "open": b.open, "high": b.high, "low": b.low, "close": b.close, "volume": b.volume}
                for b in bars
            ],
            "bars_at": conn.execute("SELECT max(updated_at) AS t FROM daily_bars WHERE symbol=%s", (symbol,)).fetchone()["t"],
            "foreign": conn.execute(
                """SELECT day, foreign_buy_value::float8 AS buy, foreign_sell_value::float8 AS sell, source FROM daily_bars
                   WHERE symbol=%s AND source=ANY(%s) AND foreign_buy_value IS NOT NULL ORDER BY day DESC LIMIT 60""",
                (symbol, allowed),
            ).fetchall(),
            "financials": conn.execute(
                """SELECT year, quarter, revenue::float8, net_profit::float8, total_assets::float8, equity::float8,
                          interest_debt::float8, source, updated_at FROM financials
                   WHERE symbol=%s AND source=ANY(%s) AND year>=%s ORDER BY year DESC, quarter DESC""",
                (symbol, allowed, since.year),
            ).fetchall(),
            "actions": conn.execute(
                """SELECT exright_date, title, ratio, source FROM corporate_actions
                   WHERE symbol=%s AND source=ANY(%s) ORDER BY exright_date DESC LIMIT 30""", (symbol, allowed)
            ).fetchall(),
        }

    @app.post("/api/screener")
    def screener(body: Screen, conn: Conn, allowed: Allowed):
        where, params = ["m.sources <@ %s"], [allowed]
        for c in body.criteria:  # tên cột nằm trong danh sách cố định của Criterion
            where.append(f"m.{c.field} IS NOT NULL")
            for value, op in ((c.min, ">="), (c.max, "<=")):
                if value is not None:
                    where.append(f"m.{c.field} {op} %s")
                    params.append(value)
        if body.boards:
            where.append("(l.board = ANY(%s) OR l.segment = ANY(%s))")
            params += [body.boards, body.boards]
        columns = ", ".join(f"m.{c}::float8" for c in ingest.METRICS)
        rows = conn.execute(
            f"""SELECT m.symbol, s.name, l.board, l.segment, {columns}, m.period, m.sources, m.price_at, m.updated_at
                FROM metrics m JOIN securities s USING (symbol)
                JOIN listings l ON l.symbol=m.symbol AND l.valid_to IS NULL
                WHERE {" AND ".join(where)} ORDER BY m.avg_value_20 DESC NULLS LAST, m.symbol""",
            params,
        ).fetchall()
        total = conn.execute("SELECT count(*) AS n FROM metrics WHERE sources <@ %s", (allowed,)).fetchone()["n"]
        return {"rows": rows, "total": total}

    @app.put("/api/watchlist/{symbol}", dependencies=[Depends(owner)])
    def watch(symbol: str, conn: Conn):
        done = conn.execute(
            "INSERT INTO watchlist (symbol) SELECT symbol FROM securities WHERE symbol=%s ON CONFLICT DO NOTHING", (symbol,)
        )
        return {"ok": True, "added": done.rowcount}

    @app.delete("/api/watchlist/{symbol}", dependencies=[Depends(owner)])
    def unwatch(symbol: str, conn: Conn):
        conn.execute("DELETE FROM watchlist WHERE symbol=%s", (symbol,))
        return {"ok": True}

    @app.get("/api/filters", dependencies=[Depends(owner)])
    def filters(conn: Conn):
        return conn.execute("SELECT id, name, criteria FROM saved_filters ORDER BY name").fetchall()

    @app.post("/api/filters", dependencies=[Depends(owner)])
    def save_filter(body: SavedFilter, conn: Conn):
        return conn.execute(
            """INSERT INTO saved_filters (name, criteria) VALUES (%s, %s)
               ON CONFLICT (name) DO UPDATE SET criteria=EXCLUDED.criteria RETURNING id, name, criteria""",
            (body.name.strip(), Jsonb(body.criteria.model_dump())),
        ).fetchone()

    @app.delete("/api/filters/{filter_id}", dependencies=[Depends(owner)])
    def delete_filter(filter_id: int, conn: Conn):
        conn.execute("DELETE FROM saved_filters WHERE id=%s", (filter_id,))
        return {"ok": True}

    app.include_router(posts.make_router(owner))
    app.include_router(commodities.make_router(allowed_sources, conn_dep))
    return app
