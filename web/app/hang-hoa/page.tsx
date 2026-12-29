"use client";
import Link from "next/link";
import { Fragment, useMemo, useRef, useState } from "react";
import { CommodityChart } from "@/components/CommodityChart";
import { Shell } from "@/components/Shell";
import { usePolling } from "@/lib/api";
import { amount, EFFECTS, period } from "@/lib/commodities";
import { day, EMPTY, minute, percentSigned, price, ratio } from "@/lib/format";
import type { Commodity, CommodityDetail, CommoditySource, Effect } from "@/lib/types";

const color = (x: number | null) => (x == null || x === 0 ? "" : x > 0 ? "up" : "down");
const Change = ({ x }: { x: number | null }) => <td className={color(x)}>{percentSigned(x)}</td>;
const FILTERS = [["", "Tất cả"], ["up", "Có lợi khi giá tăng"], ["down", "Bất lợi khi giá tăng"], ["mixed", "Hai chiều"]] as const;

function Sources({ sources }: { sources: CommoditySource[] }) {
  return (
    <div className="muted note sources">
      {sources.map((s) => (
        <p key={s.code}>
          Nguồn: <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a>
          {s.code === "worldbank" ? ", bình quân tháng, giấy phép CC BY 4.0" : ", giá dầu Brent giao ngay theo ngày, nguồn công bố trễ vài ngày"}
          {s.published && `, công bố ${day(s.published)}`}. {s.fetched_at ? `Lấy lúc ${minute(s.fetched_at)}.` : "Chưa lấy được số liệu."}
          {s.error && <span className="warn"> Lần thử lúc {minute(s.tried_at)} có lỗi: {s.error}. {s.fetched_at && "Số đang hiện có thể đã cũ."}</span>}
        </p>
      ))}
    </div>
  );
}

function Detail({ code }: { code: string }) {
  const { data: d, error } = usePolling<CommodityDetail>(`/commodities/${code}`, 60_000);
  const [effect, setEffect] = useState<Effect | "">("");
  // Giữ nguyên biểu đồ khi số liệu không đổi, để không mất vị trí đang xem
  const key = d ? `${d.info.code}|${d.series.length}|${d.series.at(-1)?.value}` : "";
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const series = useMemo(() => d?.series ?? [], [key]);
  if (!d) return <p className="empty">{error ?? "Đang tải"}</p>;
  const { info, stocks } = d;
  const shown = stocks.filter((s) => !effect || s.effect === effect);
  const priced = stocks.find((s) => s.price_at);
  return (
    <>
      {series.length > 1 ? <CommodityChart series={series} name={info.name} unit={info.unit} /> : <p className="empty">Chưa có lịch sử giá</p>}
      <p className="muted note">
        {info.note}. {info.position_5y != null && `Trong 5 năm, thấp nhất ${amount(info.low_5y)} và cao nhất ${amount(info.high_5y)} ${info.unit}.`}
      </p>
      <div className="section-head related">
        <h2>Cổ phiếu liên quan</h2>
        <div className="tabs" role="group" aria-label="Tác động">
          {FILTERS.filter(([id]) => !id || stocks.some((s) => s.effect === id)).map(([id, label]) => <button key={id} aria-pressed={effect === id} onClick={() => setEffect(id)}>{label}</button>)}
        </div>
      </div>
      <div className="wide"><table>
        <thead><tr><th>Mã</th><th className="text">Khi giá tăng</th><th className="text">Lý do và nguồn</th><th>Giá</th><th>Hôm nay</th><th title="Tương quan giữa % thay đổi hằng tháng của giá hàng hóa và giá cổ phiếu, tối đa 36 tháng">Tương quan</th></tr></thead>
        <tbody>{shown.map((s) => (
          <tr key={s.symbol}>
            <td>{s.known ? <Link className="sym" href={`/co-phieu/${s.symbol}`} title={s.name ?? undefined}>{s.symbol}</Link> : <strong>{s.symbol}</strong>}</td>
            <td className="text"><span className={`effect ${s.effect}`} title={EFFECTS[s.effect].note}>{EFFECTS[s.effect].label}</span></td>
            <td className="text reason">{s.reason}. <a className="muted" href={s.article.url} target="_blank" rel="noreferrer">{s.article.title}, {day(s.article.day)}</a></td>
            <td>{price(s.price)}</td><Change x={s.change} />
            <td>{s.correlation == null ? EMPTY : <>{ratio(s.correlation)} <small>({s.correlation_months} tháng)</small></>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <p className="muted note">
        {priced ? `Giá cổ phiếu: nghìn đồng, nguồn ${priced.price_source === "ssi" ? "SSI FastConnect" : priced.price_source}, lúc ${minute(priced.price_at)}. `
          : "Giá cổ phiếu và tương quan để trống cho đến khi bạn nhập khóa SSI và hệ thống nạp xong dữ liệu thật. "}
        Tương quan từ −1 đến 1, tính trên % thay đổi hằng tháng trong tối đa 36 tháng, cần ít nhất 24 tháng. Tương quan không chứng minh quan hệ nhân quả.
      </p>
    </>
  );
}

export default function CommoditiesPage() {
  const { data, error } = usePolling<{ rows: Commodity[]; sources: CommoditySource[] }>("/commodities", 60_000);
  const [picked, setPicked] = useState("brent");
  const [query, setQuery] = useState("");
  const detail = useRef<HTMLElement>(null);
  const pick = (code: string) => {
    setPicked(code);
    // Màn hình hẹp: phần chi tiết nằm dưới bảng nên phải cuộn tới
    if (window.matchMedia("(max-width: 1300px)").matches) detail.current?.scrollIntoView({ behavior: "smooth" });
  };
  const q = query.trim().toLowerCase();
  const rows = (data?.rows ?? []).filter((c) => !q || c.name.toLowerCase().includes(q) || c.links.some((x) => x.symbol.toLowerCase().includes(q)));
  const groups = [...new Set(rows.map((c) => c.group))];
  const code = rows.some((c) => c.code === picked) ? picked : rows[0]?.code;

  return (
    <Shell>
      <div className="bar">
        <h1>Hàng hóa và cổ phiếu liên quan</h1>
        <input type="search" placeholder="Tìm mặt hàng hoặc mã" aria-label="Tìm mặt hàng hoặc mã" maxLength={40} value={query} onChange={(e) => setQuery(e.target.value)} />
        <span className="muted">Bấm một mặt hàng để xem biểu đồ và nhóm cổ phiếu</span>
      </div>
      {error && !data && <p className="empty">{error}</p>}
      {data && (
        <div className="commodities">
          <section aria-label="Bảng giá hàng hóa">
            <div className="wide"><table>
              <thead><tr><th>Mặt hàng</th><th>Giá, kỳ số liệu</th><th>1 tháng</th><th>3 tháng</th><th>Từ đầu năm</th><th>12 tháng</th><th title="0% là thấp nhất 5 năm, 100% là cao nhất 5 năm">Vùng giá 5 năm</th></tr></thead>
              <tbody>{groups.map((g) => (
                <Fragment key={g}>
                  <tr className="group"><th colSpan={7} scope="colgroup">{g}</th></tr>
                  {rows.filter((c) => c.group === g).map((c) => (
                    <tr key={c.code} className={c.code === code ? "picked" : ""} onClick={() => pick(c.code)}>
                      <td><button aria-pressed={c.code === code}><strong>{c.name}</strong><small>{c.unit}</small></button></td>
                      <td><strong>{amount(c.value)}</strong><small>{period(c)}</small></td>
                      <Change x={c.change_1m} /><Change x={c.change_3m} /><Change x={c.change_ytd} /><Change x={c.change_12m} />
                      <td>{c.position_5y == null ? EMPTY : <span className="range"><i style={{ left: `${c.position_5y * 100}%` }} /><span>{Math.round(c.position_5y * 100)}%</span></span>}</td>
                    </tr>
                  ))}
                </Fragment>
              ))}</tbody>
            </table></div>
            {rows.length === 0 && <p className="empty">Không có mặt hàng hoặc mã phù hợp.</p>}
            <Sources sources={data.sources} />
            <p className="muted note">Chưa có thép HRC, thép xây dựng, heo hơi, PVC và than cốc vì chưa tìm được nguồn miễn phí cho phép dùng lại.</p>
          </section>
          {code && <section ref={detail} aria-label="Chi tiết mặt hàng"><Detail key={code} code={code} /></section>}
        </div>
      )}
      {!data && !error && <p className="empty">Đang tải</p>}
    </Shell>
  );
}
