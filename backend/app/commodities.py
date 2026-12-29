"""Trang Hàng hóa: danh mục, nhóm cổ phiếu liên quan, lấy giá định kỳ và API."""

import logging
import threading
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path as File
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from psycopg import Connection
from psycopg.rows import dict_row

from . import formulas as f
from . import ingest
from .config import VN
from .providers import eia, worldbank

log = logging.getLogger("commodities")
SCHEMA = File(__file__).with_name("commodities.sql").read_text(encoding="utf-8")
SINCE = date(2000, 1, 1)
REFRESH = timedelta(hours=12)
RETRY = timedelta(hours=1)
SOURCES = {s.SOURCE.code: s.SOURCE for s in (worldbank, eia)}
CORRELATION_MONTHS = 36
DAILY_GAP = 10  # ngày nghỉ lễ dài nhất chấp nhận khi tìm giá gốc của chuỗi theo ngày


@dataclass(frozen=True)
class Article:
    title: str
    url: str
    day: date


VIETCAP = Article("Vietcap, qua Doanh nhân Pháp luật", "https://doanhnhan.baophapluat.vn/chung-khoan-vietcap-tiet-lo-ten-loat-co-phieu-huong-loi-khi-gia-dau-tang-vot.html", date(2026, 3, 14))
VNNEWS = Article("Viet Nam News", "https://vietnamnews.vn/economy/1801748/listed-firms-face-mixed-outlook-as-commodity-prices-fluctuate.html", date(2026, 10, 12))
BSC = Article("BSC, qua VCCI", "https://www.vcci.com.vn/news/bien-dong-gia-nang-luong-va-nhung-tac-dong-den-cac-nhom-nganh-doanh-nghiep", date(2026, 3, 13))
TBTC = Article("Thời báo Tài chính", "https://thoibaotaichinhvietnam.vn/can-kho-gia-thap-doanh-nghiep-san-xuat-ngam-ap-luc-dau-vao-198219.html", date(2026, 5, 30))
NDT_SUGAR = Article("Nhà đầu tư", "https://nhadautu.vn/mua-dong-cua-co-phieu-mia-duong-chua-ket-thuc-d102951.html", date(2026, 2, 12))
DDDN_QNS = Article("Diễn đàn Doanh nghiệp", "https://diendandoanhnghiep.vn/gia-duong-giam-sau-loi-nhuan-qns-chiu-ap-luc-10173220.html", date(2026, 3, 7))
DDDN_DBC = Article("MBS, qua Diễn đàn Doanh nghiệp", "https://diendandoanhnghiep.vn/loi-nhuan-cua-dbc-co-the-tao-day-trong-nam-2026-10178992.html", date(2026, 5, 18))
DDDN_GOLD = Article("Diễn đàn Doanh nghiệp", "https://diendandoanhnghiep.vn/co-phieu-hang-hoa-trong-chu-ky-moi-cua-nen-kinh-te-10171589.html", date(2026, 2, 15))
VIETSTOCK_RICE = Article("Vietstock", "https://en.vietstock.vn/2026/07/rice-stocks-struggle-to-gain-traction-despite-strong-export-growth-970-638579.htm", date(2026, 7, 21))


@dataclass(frozen=True)
class Link:
    """Quan hệ giữa giá hàng hóa và cổ phiếu.

    effect: up = giá hàng hóa tăng thường có lợi cho doanh nghiệp, down = bất lợi, mixed = hai chiều.
    """

    symbol: str
    effect: str
    reason: str
    article: Article


@dataclass(frozen=True)
class Commodity:
    code: str
    name: str
    group: str
    unit: str
    note: str
    column: str  # tên cột và đơn vị trong tệp World Bank
    column_unit: str
    links: tuple[Link, ...]
    eia: str | None = None  # có chuỗi giá theo ngày của EIA


RUBBER = (
    Link("PHR", "up", "Bán mủ cao su", VNNEWS),
    Link("DPR", "up", "Bán mủ cao su", VNNEWS),
    Link("GVR", "mixed", "Bán mủ cao su, nhưng biên lợi nhuận ít đổi vì doanh thu đa dạng", VNNEWS),
)
FEED = "Mua làm thức ăn chăn nuôi. Khoảng 60 đến 65% nguyên liệu là hàng nhập khẩu"

CATALOG = (
    Commodity("brent", "Dầu Brent", "Năng lượng", "USD/thùng", "Dầu thô Brent giao ngay", "Crude oil, Brent", "($/bbl)", (
        Link("BSR", "up", "Lọc dầu: lãi tồn kho và chênh lệch giá sản phẩm với dầu thô tăng", VIETCAP),
        Link("GAS", "up", "Giá khí và LPG bán ra cao hơn, mức hưởng lợi nhẹ", VIETCAP),
        Link("PVD", "up", "Nhu cầu khoan và giá thuê giàn tăng, tác động trung hạn", VIETCAP),
        Link("PVS", "up", "Nhu cầu dịch vụ dầu khí tăng, tác động trung hạn", VIETCAP),
        Link("PVT", "up", "Giá cước tàu chở dầu có thể tăng", VIETCAP),
        Link("PLX", "mixed", "Lợi nhờ tồn kho giá thấp lúc đầu, bất lợi nếu giá cao kéo dài vì giá bán lẻ bị điều tiết", VIETCAP),
        Link("OIL", "mixed", "Lợi nhờ tồn kho giá thấp lúc đầu, bất lợi nếu giá cao kéo dài vì giá bán lẻ bị điều tiết", VIETCAP),
        Link("HVN", "down", "Chi phí nhiên liệu bay", VNNEWS),
        Link("VJC", "down", "Chi phí nhiên liệu bay", VNNEWS),
        Link("NT2", "down", "Chi phí nhiên liệu phát điện, mức bất lợi nhẹ", VIETCAP),
        Link("POW", "down", "Chi phí nhiên liệu phát điện, mức bất lợi nhẹ", VIETCAP),
        Link("BMP", "down", "Hạt nhựa PVC có gốc hóa dầu. Tác động đến chậm vì có tồn kho", TBTC),
        Link("NTP", "down", "Hạt nhựa PVC có gốc hóa dầu. Tác động đến chậm vì có tồn kho", TBTC),
        Link("CSM", "down", "Nguyên liệu săm lốp có gốc hóa dầu", TBTC),
    ), eia="RBRTE"),
    Commodity("coal", "Than nhiệt Úc", "Năng lượng", "USD/tấn", "Than nhiệt, cảng Newcastle, 6.000 kcal/kg", "Coal, Australian", "($/mt)", (
        Link("PPC", "down", "Chi phí than phát điện, mức bất lợi nhẹ", VIETCAP),
        Link("QTP", "down", "Chi phí than phát điện, mức bất lợi nhẹ", VIETCAP),
    )),
    Commodity("urea", "Urê", "Phân bón", "USD/tấn", "Urê hạt trong, giao tại Trung Đông", "Urea", "($/mt)", (
        Link("DPM", "up", "Giá bán urê tăng, bù phần chi phí khí tăng", VIETCAP),
        Link("DCM", "up", "Giá bán urê tăng, bù phần chi phí khí tăng", VIETCAP),
    )),
    Commodity("dap", "DAP", "Phân bón", "USD/tấn", "Phân DAP xuất khẩu", "DAP", "($/mt)", (
        Link("DDV", "up", "Bán phân DAP, biên lợi nhuận cải thiện khi giá tăng", BSC),
    )),
    Commodity("iron", "Quặng sắt", "Kim loại", "USD/tấn khô", "Quặng 62% Fe, giao tại Trung Quốc", "Iron ore, cfr spot", "($/dmtu)", (
        Link("HPG", "down", "Nguyên liệu luyện thép lò cao. Lợi nhuận còn tùy giá thép bán ra", VNNEWS),
    )),
    Commodity("copper", "Đồng", "Kim loại", "USD/tấn", "Đồng, sàn LME", "Copper", "($/mt)", (
        Link("GEE", "mixed", "Nguyên liệu dây cáp điện, giá đồng tăng được chuyển vào giá bán", VNNEWS),
    )),
    Commodity("gold", "Vàng", "Kim loại", "USD/ounce", "Vàng thế giới, chưa phải giá SJC", "Gold", "($/troy oz)", (
        Link("PNJ", "up", "Trang sức vàng. Bài viết ghi nhận giá cổ phiếu đi cùng giá vàng", DDDN_GOLD),
    )),
    Commodity("rss3", "Cao su RSS3", "Nông sản", "USD/kg", "Cao su tờ xông khói, sàn Singapore", "Rubber, RSS3", "($/kg)", RUBBER),
    Commodity("tsr20", "Cao su TSR20", "Nông sản", "USD/kg", "Cao su khối, sàn Singapore", "Rubber, TSR20", "($/kg)", RUBBER),
    Commodity("sugar", "Đường thô", "Nông sản", "USD/kg", "Giá đường thô thế giới", "Sugar, world", "($/kg)", (
        Link("SBT", "up", "Bán đường", NDT_SUGAR),
        Link("SLS", "up", "Bán đường. Giá trong nước còn chịu ảnh hưởng của đường nhập lậu", NDT_SUGAR),
        Link("KTS", "up", "Bán đường. Giá trong nước còn chịu ảnh hưởng của đường nhập lậu", NDT_SUGAR),
        Link("QNS", "up", "Bán đường, nhưng mảng đường góp dưới 20% lợi nhuận gộp", DDDN_QNS),
    )),
    Commodity("rice", "Gạo Việt Nam 5% tấm", "Nông sản", "USD/tấn", "Gạo trắng 5% tấm xuất khẩu, giao tại Hà Nội", "Rice, Viet Namese 5%", "($/mt)", (
        Link("LTG", "up", "Xuất khẩu gạo", VIETSTOCK_RICE),
        Link("TAR", "up", "Xuất khẩu gạo", VIETSTOCK_RICE),
        Link("AGM", "up", "Xuất khẩu gạo", VIETSTOCK_RICE),
    )),
    Commodity("maize", "Ngô", "Nông sản", "USD/tấn", "Ngô Mỹ xuất khẩu", "Maize", "($/mt)", (Link("DBC", "down", FEED, DDDN_DBC),)),
    Commodity("soymeal", "Khô đậu tương", "Nông sản", "USD/tấn", "Khô đậu tương thế giới", "Soybean meal", "($/mt)", (Link("DBC", "down", FEED, DDDN_DBC),)),
)
BY_CODE = {c.code: c for c in CATALOG}


# ---------- Lấy và lưu giá ----------


def init(conn: Connection) -> None:
    conn.execute("SELECT pg_advisory_xact_lock(7003)")
    conn.execute(SCHEMA)
    conn.commit()


def save(conn: Connection, source: str, data: dict[str, dict[date, float]], published: date | None, error: str | None) -> None:
    at = datetime.now(VN)
    rows = [(code, source, day, value, at) for code, points in data.items() for day, value in points.items() if day >= SINCE]
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO commodity_prices VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (code, source, day) DO UPDATE SET value=EXCLUDED.value, updated_at=EXCLUDED.updated_at""",
            rows,
        )
    conn.execute(
        """INSERT INTO commodity_fetches VALUES (%s,%s,%s,%s,%s) ON CONFLICT (source) DO UPDATE SET
             published=COALESCE(EXCLUDED.published, commodity_fetches.published),
             fetched_at=COALESCE(EXCLUDED.fetched_at, commodity_fetches.fetched_at),
             tried_at=EXCLUDED.tried_at, error=EXCLUDED.error""",
        (source, published, at if rows else None, at, error),
    )
    conn.commit()


JOBS = {
    "worldbank": (worldbank.fetch, {c.code: (c.column, c.column_unit) for c in CATALOG}),
    "eia": (eia.fetch, {c.code: c.eia for c in CATALOG if c.eia}),
}


def refresh(conn: Connection) -> bool:
    """Lấy giá mới của mọi nguồn. Một nguồn lỗi thì giữ số cũ và ghi lại lỗi để hiện trên trang."""
    ok = True
    for source, (fetch, wanted) in JOBS.items():
        data, published, error = {}, None, None
        try:
            data, published = fetch(wanted)
            missing = [BY_CODE[c].name for c in wanted if not data.get(c)]
            if missing:
                error = "Không tìm thấy số liệu: " + ", ".join(missing)
        except Exception as e:  # noqa: BLE001 - nguồn này lỗi không được dừng nguồn kia
            error = f"Không lấy được dữ liệu ({type(e).__name__})"
        if error:
            ok = False
            log.warning("%s: %s", source, error)
        save(conn, source, data, published, error)
    return ok


def run_forever(url: str, stop: threading.Event) -> None:
    """Luồng riêng trong worker, không phụ thuộc giờ giao dịch hay khóa SSI."""
    while not stop.is_set():
        ok = False
        try:
            with psycopg.connect(url, row_factory=dict_row) as conn:
                init(conn)
                ok = refresh(conn)
        except psycopg.Error as e:
            log.warning("Không ghi được giá hàng hóa: %s", type(e).__name__)
        stop.wait((REFRESH if ok else RETRY).total_seconds())


# ---------- Tính và trả kết quả ----------

Points = list[tuple[date, float]]


def load(conn: Connection, codes: Sequence[str]) -> dict[tuple[str, str], Points]:
    out: dict[tuple[str, str], Points] = defaultdict(list)
    for r in conn.execute(
        "SELECT code, source, day, value::float8 FROM commodity_prices WHERE code=ANY(%s) ORDER BY day", (list(codes),)
    ):
        out[r["code"], r["source"]].append((r["day"], r["value"]))
    return out


def main_series(c: Commodity, data: dict[tuple[str, str], Points]) -> tuple[str, Points]:
    """Ưu tiên chuỗi theo ngày nếu mới hơn, còn lại dùng bình quân tháng."""
    monthly, daily = data.get((c.code, "worldbank"), []), data.get((c.code, "eia"), [])
    if daily and (not monthly or daily[-1][0] >= monthly[-1][0]):
        return "eia", daily
    return "worldbank", monthly


def summary(c: Commodity, source: str, points: Points) -> dict:
    gap = DAILY_GAP if source == "eia" else 0
    since = f.months_before(points[-1][0], 60) if points else SINCE
    recent = [v for d, v in points if d >= since]
    enough = bool(points) and points[0][0] <= since
    return {
        "code": c.code, "name": c.name, "group": c.group, "unit": c.unit, "note": c.note,
        "source": source if points else None, "daily": source == "eia",
        "day": points[-1][0] if points else None, "value": points[-1][1] if points else None,
        "change_1m": f.change_over(points, 1, gap), "change_3m": f.change_over(points, 3, gap),
        "change_ytd": f.change_ytd(points), "change_12m": f.change_over(points, 12, gap),
        "low_5y": min(recent) if enough else None, "high_5y": max(recent) if enough else None,
        "position_5y": f.range_position(recent) if enough else None,
        "links": [{"symbol": x.symbol, "effect": x.effect} for x in c.links],
    }


def fetch_status(conn: Connection) -> list[dict]:
    rows = {r["source"]: r for r in conn.execute("SELECT * FROM commodity_fetches")}
    return [
        {"code": s.code, "name": s.name, "url": s.url, **{k: rows.get(s.code, {}).get(k) for k in ("published", "fetched_at", "tried_at", "error")}}
        for s in SOURCES.values()
    ]


def related_stocks(conn: Connection, allowed: list[str], c: Commodity, monthly: Points) -> list[dict]:
    symbols = [x.symbol for x in c.links]
    quotes = {
        r["symbol"]: r for r in conn.execute(
            """SELECT s.symbol, s.name, q.price::float8, q.ref::float8, q.updated_at, q.source FROM securities s
               LEFT JOIN quotes q ON q.symbol=s.symbol AND q.source=ANY(%s) WHERE s.symbol=ANY(%s) AND s.source=ANY(%s)""",
            (allowed, symbols, allowed),
        )
    }
    since = f.months_before(datetime.now(VN).date().replace(day=1), CORRELATION_MONTHS + 6)
    bars = ingest.adjusted_bars(conn, list(quotes), since, allowed) if quotes else {}
    out = []
    for x in c.links:
        q = quotes.get(x.symbol)
        r, n = f.monthly_correlation(
            dict(monthly), f.monthly_average([(b.day, b.close) for b in bars.get(x.symbol, [])]), CORRELATION_MONTHS
        )
        out.append({
            "symbol": x.symbol, "effect": x.effect, "reason": x.reason,
            "article": {"title": x.article.title, "url": x.article.url, "day": x.article.day},
            "known": q is not None, "name": q and q["name"], "price": q and q["price"],
            "change": f.growth(q["price"], q["ref"]) if q else None,
            "price_at": q and q["updated_at"], "price_source": q and q["source"],
            "correlation": r, "correlation_months": n,
        })
    return out


def make_router(allowed_sources, market_conn) -> APIRouter:
    router = APIRouter(prefix="/api/commodities")

    def live_conn(request: Request):
        with request.app.state.posts_pool.connection() as conn:
            yield conn

    Live = Annotated[Connection, Depends(live_conn)]
    Market = Annotated[Connection, Depends(market_conn)]
    Allowed = Annotated[list[str], Depends(allowed_sources)]

    @router.get("")
    def listing(allowed: Allowed, conn: Live):
        data = load(conn, [c.code for c in CATALOG])
        return {"rows": [summary(c, *main_series(c, data)) for c in CATALOG], "sources": fetch_status(conn)}

    @router.get("/{code}")
    def detail(code: str, allowed: Allowed, conn: Live, market: Market):
        c = BY_CODE.get(code)
        if not c:
            raise HTTPException(404, "Không tìm thấy mặt hàng này")
        data = load(conn, [code])
        source, points = main_series(c, data)
        monthly = data.get((code, "worldbank"), [])
        return {
            "info": summary(c, source, points),
            "series": [{"time": d, "value": v} for d, v in points],
            "stocks": related_stocks(market, allowed, c, monthly),
        }

    return router
