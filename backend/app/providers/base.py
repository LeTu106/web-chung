"""Định dạng chung cho mọi nguồn. Đổi nguồn dữ liệu chỉ cần viết thêm một lớp ở thư mục này."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True)
class Source:
    code: str
    name: str
    url: str = ""
    public_display: bool = False
    is_sample: bool = False


@dataclass(frozen=True)
class Security:
    symbol: str
    name: str
    board: str
    segment: str | None = None  # PRIME, STANDARD; None khi nguồn chưa cho biết
    industry: str | None = None
    listed_shares: float | None = None
    is_bank: bool = False
    listed_from: date | None = None


@dataclass(frozen=True)
class DailyBar:
    symbol: str
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    value: float
    ref: float | None = None
    average: float | None = None
    foreign_buy_value: float | None = None
    foreign_sell_value: float | None = None


@dataclass(frozen=True)
class Action:
    symbol: str
    exright_date: date
    title: str
    ratio: str = ""


@dataclass(frozen=True)
class Financial:
    symbol: str
    year: int
    quarter: int  # 0 = cả năm
    revenue: float | None = None
    net_profit: float | None = None
    total_assets: float | None = None
    equity: float | None = None
    interest_debt: float | None = None


@dataclass(frozen=True)
class QuoteUpdate:
    """Chỉ các trường khác None mới ghi đè giá trị đang có."""

    symbol: str
    day: date
    at: datetime
    ref: float | None = None
    ceiling: float | None = None
    floor: float | None = None
    price: float | None = None
    volume: int | None = None
    value: float | None = None
    foreign_buy_value: float | None = None
    foreign_sell_value: float | None = None


class MarketProvider(Protocol):
    source: Source

    def securities(self) -> list[Security]: ...
    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]: ...
    def actions(self, start: date, end: date) -> list[Action]: ...
    def reference_quotes(self) -> list[QuoteUpdate]: ...
    def stream(self, emit: Callable[[QuoteUpdate], None], stop: Callable[[], bool]) -> None: ...


class FinancialProvider(Protocol):
    source: Source

    def financials(self, symbol: str, years: int) -> Iterable[Financial]: ...


def fetch_file(http, url: str, limit: int = 20_000_000) -> bytes:
    """Tải một tệp công khai, dừng nếu tệp lớn bất thường."""
    with http.stream("GET", url) as r:
        r.raise_for_status()
        data = bytearray()
        for chunk in r.iter_bytes():
            data += chunk
            if len(data) > limit:
                raise ValueError("Tệp tải về lớn bất thường")
    return bytes(data)
