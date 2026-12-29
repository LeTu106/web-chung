"""Ghi dữ liệu từ nguồn vào cơ sở dữ liệu và tính sẵn các tiêu chí của bộ lọc."""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from datetime import date, datetime, timedelta

from psycopg import Connection

from . import formulas as f
from .config import VN
from .providers.base import FinancialProvider, MarketProvider, QuoteUpdate, Source

log = logging.getLogger(__name__)
METRICS = (
    "price", "market_cap", "avg_value_20", "pe", "pb", "roe", "revenue_growth_q", "revenue_growth_ttm",
    "profit_growth_q", "profit_growth_ttm", "debt_to_equity", "vs_ma20", "vs_ma50", "vs_ma200",
    "rsi14", "volume_spike",
)
METRIC_LOOKBACK_DAYS = 600  # đủ hơn 200 phiên cho MA200 và RSI ổn định


def now() -> datetime:
    return datetime.now(VN)


def save_source(conn: Connection, s: Source) -> None:
    # Không ghi đè public_display: quyền này do chủ sở hữu bật sau khi có hợp đồng.
    conn.execute(
        """INSERT INTO sources VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT (code) DO UPDATE SET name=EXCLUDED.name, url=EXCLUDED.url, is_sample=EXCLUDED.is_sample""",
        (s.code, s.name, s.url, s.public_display, s.is_sample),
    )


def sync_securities(conn: Connection, p: MarketProvider, today: date) -> list[str]:
    items = p.securities()
    at = now()
    for s in items:
        conn.execute(
            """INSERT INTO securities VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (symbol) DO UPDATE SET name=EXCLUDED.name, industry=EXCLUDED.industry,
                 listed_shares=EXCLUDED.listed_shares, is_bank=EXCLUDED.is_bank,
                 source=EXCLUDED.source, updated_at=EXCLUDED.updated_at""",
            (s.symbol, s.name, s.industry, s.listed_shares, s.is_bank, p.source.code, at),
        )
        cur = conn.execute(
            "SELECT board, segment, valid_from FROM listings WHERE symbol=%s AND valid_to IS NULL", (s.symbol,)
        ).fetchone()
        if cur and cur["board"] == s.board:
            conn.execute(
                "UPDATE listings SET segment=%s WHERE symbol=%s AND valid_to IS NULL", (s.segment, s.symbol)
            )
            continue
        if cur and cur["valid_from"] < today:
            conn.execute(
                "UPDATE listings SET valid_to=%s WHERE symbol=%s AND valid_to IS NULL",
                (today - timedelta(days=1), s.symbol),
            )
        start = today if cur else (s.listed_from or date(2000, 1, 1))
        conn.execute(
            """INSERT INTO listings VALUES (%s,%s,%s,%s,NULL)
               ON CONFLICT (symbol, valid_from) DO UPDATE SET board=EXCLUDED.board, segment=EXCLUDED.segment, valid_to=NULL""",
            (s.symbol, s.board, s.segment, start),
        )
    conn.commit()
    return [s.symbol for s in items]


def sync_bars(conn: Connection, p: MarketProvider, symbol: str, end: date, years: int) -> int:
    """Lấy từ phiên cuối đang có, lùi 7 ngày để nhận các bản sửa. Lần đầu lấy đủ lịch sử."""
    last = conn.execute("SELECT max(day) AS d FROM daily_bars WHERE symbol=%s", (symbol,)).fetchone()["d"]
    start = last - timedelta(days=7) if last else end - timedelta(days=365 * years + 40)
    at = now()
    rows = [
        (b.symbol, b.day, b.open, b.high, b.low, b.close, b.volume, b.value, b.ref, b.average,
         b.foreign_buy_value, b.foreign_sell_value, p.source.code, at)
        for b in p.daily_bars(symbol, start, end)
    ]
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO daily_bars VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (symbol, day) DO UPDATE SET open=EXCLUDED.open, high=EXCLUDED.high, low=EXCLUDED.low,
                 close=EXCLUDED.close, volume=EXCLUDED.volume, value=EXCLUDED.value, ref=EXCLUDED.ref,
                 average=EXCLUDED.average, foreign_buy_value=EXCLUDED.foreign_buy_value,
                 foreign_sell_value=EXCLUDED.foreign_sell_value, source=EXCLUDED.source, updated_at=EXCLUDED.updated_at""",
            rows,
        )
    conn.commit()
    return len(rows)


def sync_actions(conn: Connection, p: MarketProvider, end: date, years: int) -> None:
    last = conn.execute("SELECT max(exright_date) AS d FROM corporate_actions").fetchone()["d"]
    start = min(last, end) - timedelta(days=30) if last else end - timedelta(days=365 * years + 40)
    at = now()
    for a in p.actions(start, end):
        conn.execute(
            """INSERT INTO corporate_actions VALUES (%s,%s,%s,%s,%s,%s)
               ON CONFLICT (symbol, exright_date, title) DO UPDATE SET ratio=EXCLUDED.ratio, updated_at=EXCLUDED.updated_at""",
            (a.symbol, a.exright_date, a.title, a.ratio, p.source.code, at),
        )
    conn.commit()


def sync_financials(conn: Connection, p: FinancialProvider, symbol: str, years: int) -> None:
    at = now()
    for x in p.financials(symbol, years):
        conn.execute(
            """INSERT INTO financials VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (symbol, year, quarter) DO UPDATE SET revenue=EXCLUDED.revenue,
                 net_profit=EXCLUDED.net_profit, total_assets=EXCLUDED.total_assets, equity=EXCLUDED.equity,
                 interest_debt=EXCLUDED.interest_debt, source=EXCLUDED.source, updated_at=EXCLUDED.updated_at""",
            (x.symbol, x.year, x.quarter, x.revenue, x.net_profit, x.total_assets, x.equity, x.interest_debt,
             p.source.code, at),
        )
    conn.commit()


def save_quotes(conn: Connection, source: str, updates: Iterable[QuoteUpdate]) -> None:
    """Ghi giá. Trường trống giữ giá trị cũ trong cùng ngày; sang ngày mới thì xóa số hôm trước."""
    cols = ("ref", "ceiling", "floor", "price", "volume", "value", "foreign_buy_value", "foreign_sell_value")
    sets = ", ".join(
        f"{c}=CASE WHEN quotes.day=EXCLUDED.day THEN COALESCE(EXCLUDED.{c}, quotes.{c}) ELSE EXCLUDED.{c} END"
        for c in cols
    )
    with conn.cursor() as cur:
        cur.executemany(
            f"""INSERT INTO quotes (symbol, day, {", ".join(cols)}, source, updated_at)
                SELECT %s::text,%s::date,%s::numeric,%s::numeric,%s::numeric,%s::numeric,%s::bigint,%s::numeric,%s::numeric,
                  %s::numeric,%s::text,%s::timestamptz WHERE EXISTS (SELECT 1 FROM securities WHERE symbol=%s)
                ON CONFLICT (symbol) DO UPDATE SET {sets}, day=EXCLUDED.day, source=EXCLUDED.source,
                  updated_at=EXCLUDED.updated_at
                WHERE quotes.day <= EXCLUDED.day""",
            [(q.symbol, q.day, *(getattr(q, c) for c in cols), source, q.at, q.symbol) for q in updates],
        )
    conn.commit()


# ---------- Đọc và tính ----------


def _num(x) -> float | None:
    return None if x is None else float(x)


def _board_on(listings: list[dict], day: date) -> str:
    for x in listings:
        if x["valid_from"] <= day and (x["valid_to"] is None or day <= x["valid_to"]):
            return x["board"]
    return listings[0]["board"] if listings else "HOSE"


def adjusted_bars(
    conn: Connection, symbols: list[str], since: date, sources: list[str] | None = None
) -> dict[str, list[f.Bar]]:
    listings, actions, raw = defaultdict(list), defaultdict(set), defaultdict(list)
    for r in conn.execute("SELECT * FROM listings WHERE symbol=ANY(%s) ORDER BY valid_from", (symbols,)):
        listings[r["symbol"]].append(r)
    for r in conn.execute("SELECT symbol, exright_date FROM corporate_actions WHERE symbol=ANY(%s)", (symbols,)):
        actions[r["symbol"]].add(r["exright_date"])
    for r in conn.execute(
        "SELECT * FROM daily_bars WHERE symbol=ANY(%s) AND day>=%s AND (%s::text[] IS NULL OR source=ANY(%s)) ORDER BY symbol, day",
        (symbols, since, sources, sources),
    ):
        raw[r["symbol"]].append(
            f.Bar(r["day"], float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), r["volume"],
                  float(r["value"]), _num(r["ref"]), _num(r["average"]), _board_on(listings[r["symbol"]], r["day"]))
        )
    return {s: f.adjust_bars(b, frozenset(actions[s])) for s, b in raw.items()}


def with_today(bars: list[f.Bar], quote: dict | None, has_action: bool, board: str) -> list[f.Bar]:
    """Điều chỉnh lịch sử theo tham chiếu hôm nay và bỏ phiên trùng ngày với bảng giá."""
    if not quote or quote["price"] is None:
        return bars
    done = [b for b in bars if b.day < quote["day"]]
    if not done or (bars and bars[-1].day > quote["day"]):
        return bars
    price = float(quote["price"])
    today = f.Bar(quote["day"], price, price, price, price, 0, 0, _num(quote["ref"]), None, board)
    k = f.adjustment_factor(done[-1], today, has_action)
    if k == 1.0:
        return done
    return [replace(b, open=b.open * k, high=b.high * k, low=b.low * k, close=b.close * k) for b in done]


def recompute_metrics(conn: Connection) -> int:
    today = now().date()
    symbols = [r["symbol"] for r in conn.execute("SELECT symbol FROM securities ORDER BY symbol")]
    bars = adjusted_bars(conn, symbols, today - timedelta(days=METRIC_LOOKBACK_DAYS))
    quotes = {r["symbol"]: r for r in conn.execute("SELECT * FROM quotes")}
    boards = {r["symbol"]: r["board"] for r in conn.execute("SELECT symbol, board FROM listings WHERE valid_to IS NULL")}
    action_today = {
        (r["symbol"], r["exright_date"])
        for r in conn.execute("SELECT symbol, exright_date FROM corporate_actions WHERE exright_date>=%s", (today - timedelta(days=7),))
    }
    quarters, fin_sources = defaultdict(list), defaultdict(set)
    for r in conn.execute("SELECT * FROM financials WHERE quarter>0 ORDER BY symbol, year, quarter"):
        quarters[r["symbol"]].append(
            f.Quarter(r["year"], r["quarter"], _num(r["revenue"]), _num(r["net_profit"]), _num(r["equity"]), _num(r["interest_debt"]))
        )
        fin_sources[r["symbol"]].add(r["source"])
    rows, at = [], now()
    for s in conn.execute("SELECT symbol, listed_shares, is_bank, source FROM securities").fetchall():
        sym, q = s["symbol"], quotes.get(s["symbol"])
        history = bars.get(sym, [])
        live = q is not None and q["price"] is not None and (not history or q["day"] >= history[-1].day)
        completed = with_today(history, q, (sym, q["day"]) in action_today, boards.get(sym, "HOSE")) if live else history
        m = f.compute_metrics(
            completed, float(q["price"]) if live else None, _num(q["volume"]) if live else None,
            _num(s["listed_shares"]), quarters[sym], s["is_bank"],
        )
        price_at = q["updated_at"] if live else (
            datetime.combine(history[-1].day, datetime.min.time(), VN).replace(hour=15) if history else None
        )
        period = f"Q{quarters[sym][-1].quarter}/{quarters[sym][-1].year}" if quarters[sym] else None
        used = sorted({s["source"]} | fin_sources[sym] | ({q["source"]} if live else set()))
        rows.append((sym, *(m[k] for k in METRICS), period, used, price_at, at))
    updates = ", ".join(f"{c}=EXCLUDED.{c}" for c in (*METRICS, "period", "sources", "price_at", "updated_at"))
    with conn.cursor() as cur:
        cur.executemany(
            f"""INSERT INTO metrics (symbol, {", ".join(METRICS)}, period, sources, price_at, updated_at)
                VALUES ({",".join(["%s"] * (len(METRICS) + 5))}) ON CONFLICT (symbol) DO UPDATE SET {updates}""",
            rows,
        )
    conn.commit()
    return len(rows)
