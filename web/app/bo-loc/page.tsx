"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Shell } from "@/components/Shell";
import { call } from "@/lib/api";
import { FIELDS, toInput, toStored } from "@/lib/fields";
import { billions, boardName, integer, price, time } from "@/lib/format";
import type { MetricKey, SavedFilter, Screen, ScreenRow } from "@/lib/types";

type Inputs = Partial<Record<MetricKey, { min: string; max: string }>>;
const BOARDS = [["PRIME", "HOSE Bảng Chính"], ["STANDARD", "HOSE Bảng Tiêu chuẩn"], ["HOSE", "HOSE, tất cả"], ["UPCOM", "UPCoM"]] as const;
const NONE = { min: "", max: "" };

export default function ScreenerPage() {
  const [inputs, setInputs] = useState<Inputs>({});
  const [boards, setBoards] = useState<string[]>([]);
  const [result, setResult] = useState<{ rows: ScreenRow[]; total: number } | null>(null);
  const [saved, setSaved] = useState<SavedFilter[]>([]);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [sort, setSort] = useState<{ key: MetricKey | "symbol"; desc: boolean }>({ key: "avg_value_20", desc: true });

  const screen: Screen = useMemo(() => ({
    boards,
    criteria: FIELDS.flatMap((f) => {
      const v = inputs[f.key] ?? NONE;
      const min = toStored(v.min, f.scale), max = toStored(v.max, f.scale);
      return min == null && max == null ? [] : [{ field: f.key, min, max }];
    }),
  }), [inputs, boards]);
  const query = JSON.stringify(screen);

  const fail = (e: unknown) => setError((e as Error).message);
  const loadSaved = useCallback(() => call<SavedFilter[]>("/filters").then(setSaved, fail), []);
  useEffect(() => { loadSaved(); }, [loadSaved]);
  useEffect(() => {
    let live = true;
    const run = () => call<{ rows: ScreenRow[]; total: number }>("/screener", { method: "POST", body: JSON.parse(query) })
      .then((r) => { if (live) { setResult(r); setError(""); } }, (e) => live && fail(e));
    const wait = setTimeout(run, 300);
    const again = setInterval(() => { if (!document.hidden) run(); }, 60_000);
    return () => { live = false; clearTimeout(wait); clearInterval(again); };
  }, [query]);

  const set = (key: MetricKey, side: "min" | "max", value: string) =>
    setInputs((s) => ({ ...s, [key]: { ...(s[key] ?? NONE), [side]: value } }));
  const apply = (f: SavedFilter) => {
    setBoards(f.criteria.boards);
    setInputs(Object.fromEntries(f.criteria.criteria.map((c) => {
      const scale = FIELDS.find((x) => x.key === c.field)!.scale;
      return [c.field, { min: toInput(c.min, scale), max: toInput(c.max, scale) }];
    })));
    setName(f.name);
  };
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await call("/filters", { method: "POST", body: { name, criteria: screen } }); await loadSaved(); } catch (err) { fail(err); }
  };
  const remove = async (f: SavedFilter) => {
    try { await call(`/filters/${f.id}`, { method: "DELETE" }); await loadSaved(); } catch (err) { fail(err); }
  };

  const rows = useMemo(() => [...(result?.rows ?? [])].sort((a, b) => {
    if (sort.key === "symbol") return (sort.desc ? -1 : 1) * a.symbol.localeCompare(b.symbol);
    const x = a[sort.key], y = b[sort.key];
    if (x == null || y == null) return x == null && y == null ? 0 : x == null ? 1 : -1;
    return sort.desc ? y - x : x - y;
  }), [result, sort]);
  const header = (key: MetricKey | "symbol", label: string) => (
    <th key={key} aria-sort={sort.key === key ? (sort.desc ? "descending" : "ascending") : undefined}>
      <button onClick={() => setSort((s) => ({ key, desc: s.key === key ? !s.desc : key !== "symbol" }))}>{label}{sort.key === key ? (sort.desc ? " ↓" : " ↑") : ""}</button>
    </th>
  );
  const updated = rows[0]?.updated_at;

  return (
    <Shell>
      <div className="screener">
        <aside>
          <h1>Bộ lọc cổ phiếu</h1>
          <fieldset><legend>Sàn</legend>
            {BOARDS.map(([id, label]) => (
              <label key={id} className="check"><input type="checkbox" checked={boards.includes(id)}
                onChange={(e) => setBoards((b) => (e.target.checked ? [...b, id] : b.filter((x) => x !== id)))} />{label}</label>
            ))}
          </fieldset>
          <fieldset className="criteria"><legend>Tiêu chí</legend>
            {FIELDS.map((f) => (
              <div key={f.key} className="criterion">
                <span id={f.key}>{f.label} <small>({f.unit})</small></span>
                <input inputMode="decimal" placeholder="từ" aria-label={`${f.label}, từ`} value={inputs[f.key]?.min ?? ""} onChange={(e) => set(f.key, "min", e.target.value)} />
                <input inputMode="decimal" placeholder="đến" aria-label={`${f.label}, đến`} value={inputs[f.key]?.max ?? ""} onChange={(e) => set(f.key, "max", e.target.value)} />
                <small className="muted">{f.note}</small>
              </div>
            ))}
          </fieldset>
        </aside>
        <section className="results">
          <div className="bar">
            <p><strong>{result ? integer(rows.length) : "…"}</strong> trên {result ? integer(result.total) : "…"} mã phù hợp</p>
            <button className="quiet" onClick={() => { setInputs({}); setBoards([]); setName(""); }}>Xóa tiêu chí</button>
            <form onSubmit={save} className="save">
              <input placeholder="Tên bộ lọc" aria-label="Tên bộ lọc" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
              <button className="primary">Lưu bộ lọc</button>
            </form>
          </div>
          {saved.length > 0 && <div className="saved">{saved.map((f) => (
            <span key={f.id}><button onClick={() => apply(f)}>{f.name}</button><button aria-label={`Xóa bộ lọc ${f.name}`} onClick={() => remove(f)}>×</button></span>
          ))}</div>}
          {error && <p className="warn" role="alert">{error}</p>}
          <div className="scroll">
            <table>
              <thead><tr>{header("symbol", "Mã")}<th className="text">Sàn</th>{header("price", "Giá")}{header("market_cap", "Vốn hóa (tỷ)")}{FIELDS.map((f) => header(f.key, f.short))}<th>BCTC</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.symbol}>
                  <td><Link href={`/co-phieu/${r.symbol}`} className="sym" title={r.name}>{r.symbol}</Link></td>
                  <td className="text">{boardName(r.board, r.segment)}</td><td>{price(r.price)}</td><td>{billions(r.market_cap)}</td>
                  {FIELDS.map((f) => <td key={f.key}>{f.format(r[f.key])}</td>)}<td>{r.period ?? "–"}</td>
                </tr>
              ))}</tbody>
            </table>
            {result && rows.length === 0 && <p className="empty">{result.total ? "Không có mã nào đạt mọi tiêu chí. Hãy nới một ngưỡng." : "Chưa có dữ liệu để lọc."}</p>}
          </div>
          <p className="muted note">Kết quả chỉ phản ánh tiêu chí bạn chọn, không phải khuyến nghị mua bán. Mã thiếu dữ liệu ở một tiêu chí sẽ bị loại khi dùng tiêu chí đó. {updated && `Tính lúc ${time(updated)}.`}</p>
        </section>
      </div>
    </Shell>
  );
}
