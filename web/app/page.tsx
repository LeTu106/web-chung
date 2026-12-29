"use client";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { Shell } from "@/components/Shell";
import { Star } from "@/components/Star";
import { usePolling } from "@/lib/api";
import { billions, billionsSigned, integer, percentSigned, price, priceChange, tone } from "@/lib/format";
import type { BoardRow } from "@/lib/types";

const TABS: [string, string, (r: BoardRow) => boolean][] = [
  ["watch", "Theo dõi", (r) => r.watched],
  ["all", "Tất cả", () => true],
  ["prime", "HOSE Bảng Chính", (r) => r.segment === "PRIME"],
  ["standard", "HOSE Bảng Tiêu chuẩn", (r) => r.segment === "STANDARD"],
  ["hose", "HOSE", (r) => r.board === "HOSE"],
  ["upcom", "UPCoM", (r) => r.board === "UPCOM"],
];
const change = (r: BoardRow) => (r.price == null || r.ref == null ? null : r.price - r.ref);
const pct = (r: BoardRow) => { const c = change(r); return c == null || !r.ref ? null : c / r.ref; };
const net = (r: BoardRow) => (r.foreign_buy_value == null || r.foreign_sell_value == null ? null : r.foreign_buy_value - r.foreign_sell_value);
const COLS: [string, string, (r: BoardRow) => number | string | null][] = [
  ["Mã", "symbol", (r) => r.symbol], ["Trần", "ceiling", (r) => r.ceiling], ["Sàn", "floor", (r) => r.floor], ["TC", "ref", (r) => r.ref],
  ["Giá khớp", "price", (r) => r.price], ["+/-", "change", change], ["%", "pct", pct], ["Khối lượng", "volume", (r) => r.volume],
  ["Giá trị (tỷ)", "value", (r) => r.value], ["NN mua (tỷ)", "fb", (r) => r.foreign_buy_value], ["NN bán (tỷ)", "fs", (r) => r.foreign_sell_value],
  ["NN ròng (tỷ)", "net", net],
];
const ROW = 32;

export default function BoardPage() {
  const { data, error, setData } = usePolling<{ rows: BoardRow[] }>("/board", 5_000);
  const [tab, setTab] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState({ key: "value", desc: true });
  const box = useRef<HTMLDivElement>(null);
  const [view, setView] = useState({ top: 0, height: 800 });

  const rows = useMemo(() => {
    const test = TABS.find((t) => t[0] === tab)![2];
    const q = query.trim().toLowerCase();
    const get = COLS.find((c) => c[1] === sort.key)![2];
    return (data?.rows ?? [])
      .filter((r) => test(r) && (!q || r.symbol.toLowerCase().includes(q) || r.name.toLowerCase().includes(q)))
      .sort((a, b) => {
        const x = get(a), y = get(b);
        if (x == null || y == null) return x == null && y == null ? a.symbol.localeCompare(b.symbol) : x == null ? 1 : -1;
        const d = typeof x === "string" ? x.localeCompare(y as string) : x - (y as number);
        return (sort.desc ? -d : d) || a.symbol.localeCompare(b.symbol);
      });
  }, [data, tab, query, sort]);

  // Chỉ vẽ các dòng đang nhìn thấy: toàn thị trường có hơn 1.500 mã
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const update = () => setView({ top: el.scrollTop, height: el.clientHeight });
    update();
    el.addEventListener("scroll", update, { passive: true });
    const watch = new ResizeObserver(update);
    watch.observe(el);
    return () => { el.removeEventListener("scroll", update); watch.disconnect(); };
  }, []);
  const first = Math.min(Math.max(0, Math.floor(view.top / ROW) - 8), Math.max(0, rows.length - 1));
  const last = Math.min(rows.length, Math.ceil((view.top + view.height) / ROW) + 8);
  const segmentsKnown = data?.rows.some((r) => r.segment) ?? true;

  const setWatched = (symbol: string, watched: boolean) =>
    setData((d) => d && { rows: d.rows.map((r) => (r.symbol === symbol ? { ...r, watched } : r)) });

  return (
    <Shell>
      <div className="bar">
        <h1>Bảng giá</h1>
        <div className="tabs" role="group" aria-label="Sàn">
          {TABS.map(([id, label]) => <button key={id} aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
        </div>
        <input type="search" placeholder="Tìm mã hoặc tên" aria-label="Tìm mã hoặc tên" value={query} onChange={(e) => setQuery(e.target.value)} />
        <span className="muted">{integer(rows.length)} mã. Giá: nghìn đồng</span>
      </div>
      {error && !data && <p className="empty">{error}</p>}
      {!segmentsKnown && (tab === "prime" || tab === "standard") && <p className="empty">Nguồn dữ liệu chưa cung cấp phân loại bảng của HOSE. Hãy xem ở mục HOSE.</p>}
      <div className="scroll" ref={box}>
        <table className="board">
          <thead><tr>
            <th className="starcol"><span className="sr">Theo dõi</span></th>
            {COLS.map(([label, key]) => (
              <th key={key} aria-sort={sort.key === key ? (sort.desc ? "descending" : "ascending") : undefined}>
                <button onClick={() => setSort((s) => ({ key, desc: s.key === key ? !s.desc : key !== "symbol" }))}>
                  {label}{sort.key === key ? (sort.desc ? " ↓" : " ↑") : ""}
                </button>
              </th>
            ))}
          </tr></thead>
          <tbody>
            {first > 0 && <tr aria-hidden style={{ height: first * ROW }}><td colSpan={13} /></tr>}
            {rows.slice(first, last).map((r) => {
              const t = tone(r.price, r.ref, r.ceiling, r.floor), n = net(r);
              return (
                <tr key={r.symbol} style={{ height: ROW }}>
                  <td className="starcol"><Star symbol={r.symbol} on={r.watched} onChange={(on) => setWatched(r.symbol, on)} /></td>
                  <td><Link href={`/co-phieu/${r.symbol}`} className={`sym ${t}`} title={r.name}>{r.symbol}</Link></td>
                  <td className="ceil">{price(r.ceiling)}</td><td className="floor">{price(r.floor)}</td><td className="flat">{price(r.ref)}</td>
                  <td className={`strong ${t}`}>{price(r.price)}</td><td className={t}>{priceChange(change(r))}</td><td className={t}>{percentSigned(pct(r))}</td>
                  <td>{integer(r.volume)}</td><td>{billions(r.value)}</td><td>{billions(r.foreign_buy_value)}</td><td>{billions(r.foreign_sell_value)}</td>
                  <td className={n == null || n === 0 ? "" : n > 0 ? "up" : "down"}>{billionsSigned(n)}</td>
                </tr>
              );
            })}
            {last < rows.length && <tr aria-hidden style={{ height: (rows.length - last) * ROW }}><td colSpan={13} /></tr>}
          </tbody>
        </table>
        {data && rows.length === 0 && (
          <p className="empty">{tab === "watch" && !query ? "Chưa có mã theo dõi. Bấm dấu sao cạnh một mã để thêm vào đây." : data.rows.length ? "Không có mã phù hợp." : "Đang nạp dữ liệu lần đầu. Lịch sử toàn thị trường có thể mất nhiều phút."}</p>
        )}
        {!data && !error && <p className="empty">Đang tải bảng giá</p>}
      </div>
    </Shell>
  );
}
