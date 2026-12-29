"""Đối chiếu nguồn dữ liệu trước khi tin dùng.

    python -m app.check_source ssi  FPT VNM HPG ...   # lịch sử, tham chiếu, giá điều chỉnh
    python -m app.check_source fhsc FPT               # liệt kê mã chỉ tiêu báo cáo tài chính
"""

import sys
from datetime import datetime, timedelta

from .config import VN, Settings
from .formulas import tick_size

DEFAULT = ["FPT", "VNM", "HPG", "VCB", "MWG", "SSI", "VIC", "ACV", "SHS", "PVS"]


def check_ssi(symbols: list[str]) -> None:
    from .providers.ssi import SsiProvider

    s = Settings()
    p = SsiProvider(s.ssi_api_key, s.ssi_api_secret)
    today = datetime.now(VN).date()
    boards = {x.symbol: x for x in p.securities()}
    print(f"SSI: {len(boards)} cổ phiếu. Kiểm tra lúc {datetime.now(VN):%H:%M %d/%m/%Y}")
    refs = {q.symbol: q for q in p.reference_quotes()}
    for sym in symbols:
        info = boards.get(sym)
        if not info:
            print(f"{sym}: không có trong danh sách SSI")
            continue
        bars = p.daily_bars(sym, today - timedelta(days=365 * s.history_years), today)
        if not bars:
            print(f"{sym}: không có lịch sử")
            continue
        jumps = [
            f"{b.day:%d/%m/%Y} ({a.close:,.0f} -> TC {b.ref:,.0f})"
            for a, b in zip(bars, bars[1:])
            if info.board != "UPCOM" and b.ref and abs(b.ref - a.close) > tick_size(b.ref, info.board)
        ]
        q = refs.get(sym)
        print(
            f"{sym} [{info.board} {info.segment or 'chưa rõ bảng'}] {len(bars)} phiên, "
            f"{bars[0].day:%d/%m/%Y} đến {bars[-1].day:%d/%m/%Y}, đóng cửa {bars[-1].close:,.0f}đ, "
            f"tham chiếu mới nhất {q.ref if q else 'không có'}"
        )
        print(f"    Ngày tham chiếu khác đóng cửa phiên trước: {len(jumps)}. {'; '.join(jumps[-4:])}")
    print(
        "\nCách đọc: nếu các ngày trên trùng ngày giao dịch không hưởng quyền thì SSI trả giá GỐC, đúng giả định. "
        "Nếu mã có trả cổ tức mà số ngày bằng 0 thì SSI có thể đã điều chỉnh sẵn, cần báo lại trước khi dùng."
    )


def check_fhsc(symbols: list[str]) -> None:
    from .providers.fhsc import FhscProvider

    p = FhscProvider(Settings().fhsc_api_key)
    for sym in symbols:
        for kind in ("income-statement", "balance-sheet"):
            rows = p.statement(sym, kind, "quarterly")
            print(f"\n{sym} {kind}: {len(rows)} quý")
            for key, value in (rows[0] if rows else {}).items():
                print(f"    {key} = {value}")
    print("\nĐối chiếu với báo cáo gốc rồi điền mã vào app/providers/fhsc_fields.json")


if __name__ == "__main__":
    kind, *symbols = sys.argv[1:] or ["ssi"]
    {"ssi": check_ssi, "fhsc": check_fhsc}[kind](symbols or (DEFAULT if kind == "ssi" else ["FPT"]))
