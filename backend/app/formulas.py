"""Công thức tài chính. Hàm thuần: không đọc cơ sở dữ liệu, không gọi mạng.

Quy ước: thiếu dữ liệu hoặc phép tính không có ý nghĩa thì trả về None, không trả về 0.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from math import sqrt

# Giá tham chiếu và giá phiên trước cách nhau quá số ngày này thì có thể do thiếu dữ liệu,
# nên chỉ điều chỉnh khi có sự kiện quyền xác nhận.
MAX_GAP_DAYS = 12


@dataclass(frozen=True)
class Bar:
    """Một phiên giao dịch, giá chưa điều chỉnh, đơn vị đồng."""

    day: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    value: float
    ref: float | None = None  # giá tham chiếu của phiên
    average: float | None = None  # giá bình quân, UPCoM dùng để tính tham chiếu phiên sau
    board: str = "HOSE"


@dataclass(frozen=True)
class Quarter:
    """Số liệu một quý, đơn vị đồng. Lợi nhuận và vốn chủ thuộc cổ đông công ty mẹ."""

    year: int
    quarter: int
    revenue: float | None = None
    net_profit: float | None = None
    equity: float | None = None
    interest_debt: float | None = None

    @property
    def index(self) -> int:
        return self.year * 4 + self.quarter - 1


# ---------- Giá điều chỉnh ----------


def tick_size(price: float, board: str) -> int:
    """Bước giá cổ phiếu: HOSE theo khoảng giá, HNX và UPCoM là 100 đồng."""
    if board != "HOSE":
        return 100
    if price < 10_000:
        return 10
    if price < 50_000:
        return 50
    return 100


def adjustment_factor(prev: Bar, cur: Bar, has_action: bool) -> float:
    """Hệ số điều chỉnh cho mọi giá TRƯỚC phiên `cur`.

    Ngày giao dịch không hưởng quyền, sở hạ giá tham chiếu so với giá cơ sở của phiên trước
    (giá đóng cửa ở HOSE và HNX, giá bình quân ở UPCoM). Tỷ lệ giữa hai giá là hệ số điều chỉnh.
    Chuyển sàn không phải sự kiện quyền nên không điều chỉnh.
    """
    if cur.ref is None or cur.ref <= 0 or prev.board != cur.board:
        return 1.0
    basis = prev.close
    if cur.board == "UPCOM":
        if not prev.average or prev.average <= 0:
            return 1.0
        basis = prev.average
    if basis <= 0:
        return 1.0
    tick = tick_size(cur.ref, cur.board)
    if abs(cur.ref - basis) < tick:
        return 1.0
    if not has_action and (
        abs(cur.ref - basis) <= tick or (cur.day - prev.day).days > MAX_GAP_DAYS
    ):
        return 1.0
    return cur.ref / basis


def adjust_bars(bars: Sequence[Bar], action_days: frozenset[date] = frozenset()) -> list[Bar]:
    """Điều chỉnh lùi giá theo cổ tức và chia tách. `bars` xếp từ cũ đến mới."""
    out: list[Bar] = []
    factor = 1.0
    for i in range(len(bars) - 1, -1, -1):
        bar = bars[i]
        out.append(
            replace(
                bar,
                open=bar.open * factor,
                high=bar.high * factor,
                low=bar.low * factor,
                close=bar.close * factor,
            )
        )
        if i > 0:
            factor *= adjustment_factor(bars[i - 1], bar, bar.day in action_days)
    out.reverse()
    return out


# ---------- Kỹ thuật ----------


def sma(values: Sequence[float], n: int) -> float | None:
    """Trung bình cộng n giá trị cuối."""
    if n <= 0 or len(values) < n:
        return None
    return sum(values[-n:]) / n


def price_vs_ma(closes: Sequence[float], n: int) -> float | None:
    """Giá cuối so với MA(n): 0.05 nghĩa là cao hơn 5%."""
    ma = sma(closes, n)
    return None if not ma else closes[-1] / ma - 1


def rsi(closes: Sequence[float], n: int = 14) -> float | None:
    """RSI làm mượt theo Wilder, thang 0 đến 100."""
    if len(closes) < n + 1:
        return None
    changes = [b - a for a, b in zip(closes, closes[1:])]
    gain = sum(max(c, 0.0) for c in changes[:n]) / n
    loss = sum(max(-c, 0.0) for c in changes[:n]) / n
    for c in changes[n:]:
        gain = (gain * (n - 1) + max(c, 0.0)) / n
        loss = (loss * (n - 1) + max(-c, 0.0)) / n
    if gain == 0 and loss == 0:
        return 50.0
    if loss == 0:
        return 100.0
    return 100 - 100 / (1 + gain / loss)


def volume_spike(volume: float | None, previous: Sequence[float], n: int = 20) -> float | None:
    """Khối lượng phiên đang xét chia trung bình n phiên TRƯỚC đó."""
    avg = sma(previous, n)
    return None if volume is None or not avg else volume / avg


# ---------- Cơ bản ----------


def ttm(quarters: Sequence[Quarter], field: str, offset: int = 0) -> float | None:
    """Tổng 4 quý liền nhau. offset=4 là 4 quý trước đó. Thiếu một quý thì trả None."""
    if not quarters:
        return None
    by_index = {q.index: q for q in quarters}
    last = max(by_index) - offset
    total = 0.0
    for i in range(last - 3, last + 1):
        value = getattr(by_index[i], field) if i in by_index else None
        if value is None:
            return None
        total += value
    return total


def latest(quarters: Sequence[Quarter], field: str, offset: int = 0) -> float | None:
    """Giá trị của quý mới nhất, hoặc của quý cách đó `offset` quý."""
    if not quarters:
        return None
    by_index = {q.index: q for q in quarters}
    q = by_index.get(max(by_index) - offset)
    return None if q is None else getattr(q, field)


def market_cap(price: float | None, shares: float | None) -> float | None:
    if not price or not shares or price <= 0 or shares <= 0:
        return None
    return price * shares


def pe(cap: float | None, profit_ttm: float | None) -> float | None:
    """Bỏ trống khi lỗ hoặc hòa vốn."""
    return None if cap is None or profit_ttm is None or profit_ttm <= 0 else cap / profit_ttm


def pb(cap: float | None, equity: float | None) -> float | None:
    """Bỏ trống khi vốn chủ âm."""
    return None if cap is None or equity is None or equity <= 0 else cap / equity


def roe(profit_ttm: float | None, equity_end: float | None, equity_start: float | None) -> float | None:
    """Lợi nhuận 4 quý chia vốn chủ bình quân đầu và cuối kỳ."""
    if profit_ttm is None or equity_end is None or equity_start is None:
        return None
    if equity_end <= 0 or equity_start <= 0:
        return None
    return profit_ttm / ((equity_end + equity_start) / 2)


def growth(current: float | None, base: float | None) -> float | None:
    """Tăng trưởng. Kỳ gốc âm hoặc bằng 0 thì phần trăm không có ý nghĩa."""
    return None if current is None or base is None or base <= 0 else current / base - 1


def debt_to_equity(debt: float | None, equity: float | None, is_bank: bool) -> float | None:
    """Nợ vay chịu lãi chia vốn chủ. Không áp dụng cho ngân hàng."""
    if is_bank or debt is None or equity is None or equity <= 0:
        return None
    return debt / equity


# ---------- Hàng hóa ----------


def months_before(day: date, months: int) -> date:
    """Lùi số tháng theo lịch. 31/3 lùi một tháng là ngày cuối tháng 2."""
    index = day.year * 12 + day.month - 1 - months
    year, month = divmod(index, 12)
    for d in range(day.day, 27, -1):
        try:
            return date(year, month + 1, d)
        except ValueError:
            continue
    return date(year, month + 1, min(day.day, 28))


def change_over(points: Sequence[tuple[date, float]], months: int, max_gap_days: int = 0) -> float | None:
    """Thay đổi của giá trị cuối so với `months` tháng trước. `points` xếp từ cũ đến mới.

    Lấy giá trị gần nhất không muộn hơn ngày gốc, và không sớm hơn quá `max_gap_days` ngày.
    Số liệu tháng dùng max_gap_days=0: thiếu đúng tháng gốc thì để trống.
    """
    if not points:
        return None
    target = months_before(points[-1][0], months)
    base = next((p for p in reversed(points) if p[0] <= target), None)
    if base is None or (target - base[0]).days > max_gap_days:
        return None
    return growth(points[-1][1], base[1])


def change_ytd(points: Sequence[tuple[date, float]]) -> float | None:
    """Thay đổi so với giá trị cuối cùng của tháng 12 năm trước."""
    if not points:
        return None
    year = points[-1][0].year - 1
    base = next((p for p in reversed(points) if p[0].year == year), None)
    return None if base is None or base[0].month != 12 else growth(points[-1][1], base[1])


def range_position(values: Sequence[float]) -> float | None:
    """Vị trí của giá trị cuối trong vùng thấp nhất đến cao nhất: 0 là đáy, 1 là đỉnh."""
    if len(values) < 2 or max(values) == min(values):
        return None
    return (values[-1] - min(values)) / (max(values) - min(values))


def monthly_average(points: Sequence[tuple[date, float]]) -> dict[date, float]:
    """Bình quân theo tháng, khóa là ngày đầu tháng."""
    groups: dict[date, list[float]] = {}
    for day, value in points:
        groups.setdefault(day.replace(day=1), []).append(value)
    return {m: sum(v) / len(v) for m, v in groups.items()}


def correlation(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Hệ số tương quan Pearson, từ -1 đến 1."""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    r = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sqrt(sxx * syy)
    return max(-1.0, min(1.0, r))


def monthly_correlation(
    a: dict[date, float], b: dict[date, float], window: int = 36, minimum: int = 24
) -> tuple[float | None, int]:
    """Tương quan giữa % thay đổi hằng tháng của hai chuỗi trong `window` tháng gần nhất cùng có số.

    Trả về (hệ số, số tháng đã dùng). Ít hơn `minimum` tháng thì hệ số để trống.
    """
    shared = sorted(a.keys() & b.keys())
    if not shared:
        return None, 0
    end, xs, ys = shared[-1], [], []
    for i in range(window):
        cur, prev = months_before(end, i), months_before(end, i + 1)
        if all(k in s and s[k] > 0 for s in (a, b) for k in (cur, prev)):
            xs.append(a[cur] / a[prev] - 1)
            ys.append(b[cur] / b[prev] - 1)
    return (correlation(xs, ys) if len(xs) >= minimum else None), len(xs)


def compute_metrics(
    completed: Sequence[Bar],
    price: float | None,
    volume_today: float | None,
    shares: float | None,
    quarters: Sequence[Quarter],
    is_bank: bool,
) -> dict[str, float | None]:
    """Mọi tiêu chí của bộ lọc cho một mã.

    `completed`: các phiên đã kết thúc, giá đã điều chỉnh, cũ đến mới.
    `price`, `volume_today`: của phiên đang diễn ra; None nếu chưa có phiên mới. Khi đó giá và
    khối lượng lấy từ phiên cuối cùng đã kết thúc.
    """
    closes = [b.close for b in completed]
    volumes = [float(b.volume) for b in completed]
    values = [b.value for b in completed]
    if price is not None:
        closes.append(price)
        spike = volume_spike(volume_today, volumes)
    else:
        price = closes[-1] if closes else None
        spike = volume_spike(volumes[-1], volumes[:-1]) if volumes else None

    cap = market_cap(price, shares)
    profit = ttm(quarters, "net_profit")
    equity = latest(quarters, "equity")
    return {
        "price": price,
        "market_cap": cap,
        "avg_value_20": sma(values, 20),
        "pe": pe(cap, profit),
        "pb": pb(cap, equity),
        "roe": roe(profit, equity, latest(quarters, "equity", 4)),
        "revenue_growth_q": growth(latest(quarters, "revenue"), latest(quarters, "revenue", 4)),
        "revenue_growth_ttm": growth(ttm(quarters, "revenue"), ttm(quarters, "revenue", 4)),
        "profit_growth_q": growth(latest(quarters, "net_profit"), latest(quarters, "net_profit", 4)),
        "profit_growth_ttm": growth(profit, ttm(quarters, "net_profit", 4)),
        "debt_to_equity": debt_to_equity(latest(quarters, "interest_debt"), equity, is_bank),
        "vs_ma20": price_vs_ma(closes, 20),
        "vs_ma50": price_vs_ma(closes, 50),
        "vs_ma200": price_vs_ma(closes, 200),
        "rsi14": rsi(closes, 14),
        "volume_spike": spike,
    }
