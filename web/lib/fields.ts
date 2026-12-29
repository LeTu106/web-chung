import type { MetricKey } from "./types.ts";
import { billions, oneDecimal, percent, percentSigned, ratio } from "./format.ts";

/** scale: giá trị người dùng nhập nhân với scale ra giá trị lưu trong cơ sở dữ liệu */
export type Field = { key: MetricKey; label: string; short: string; unit: string; scale: number; format: (x: number | null) => string; note: string };

export const FIELDS: Field[] = [
  { key: "avg_value_20", label: "Giá trị giao dịch bình quân 20 phiên", short: "GTGD 20 phiên", unit: "tỷ đồng", scale: 1e9, format: billions, note: "20 phiên đã kết thúc gần nhất" },
  { key: "pe", label: "P/E", short: "P/E", unit: "lần", scale: 1, format: oneDecimal, note: "Vốn hóa / lợi nhuận công ty mẹ 4 quý. Trống khi lỗ" },
  { key: "pb", label: "P/B", short: "P/B", unit: "lần", scale: 1, format: ratio, note: "Vốn hóa / vốn chủ công ty mẹ quý gần nhất" },
  { key: "roe", label: "ROE", short: "ROE", unit: "%", scale: 0.01, format: percent, note: "Lợi nhuận 4 quý / vốn chủ bình quân đầu và cuối kỳ" },
  { key: "revenue_growth_q", label: "Tăng trưởng doanh thu quý", short: "DT quý", unit: "%", scale: 0.01, format: percentSigned, note: "So với cùng quý năm trước" },
  { key: "revenue_growth_ttm", label: "Tăng trưởng doanh thu 4 quý", short: "DT 4 quý", unit: "%", scale: 0.01, format: percentSigned, note: "4 quý gần nhất so với 4 quý trước đó" },
  { key: "profit_growth_q", label: "Tăng trưởng lợi nhuận quý", short: "LN quý", unit: "%", scale: 0.01, format: percentSigned, note: "So với cùng quý năm trước. Trống khi kỳ gốc lỗ" },
  { key: "profit_growth_ttm", label: "Tăng trưởng lợi nhuận 4 quý", short: "LN 4 quý", unit: "%", scale: 0.01, format: percentSigned, note: "4 quý gần nhất so với 4 quý trước đó" },
  { key: "debt_to_equity", label: "Nợ vay / vốn chủ", short: "Nợ/vốn", unit: "lần", scale: 1, format: ratio, note: "Nợ vay chịu lãi. Không áp dụng cho ngân hàng" },
  { key: "vs_ma20", label: "Giá so với MA20", short: "MA20", unit: "%", scale: 0.01, format: percentSigned, note: "0% là đúng bằng MA20" },
  { key: "vs_ma50", label: "Giá so với MA50", short: "MA50", unit: "%", scale: 0.01, format: percentSigned, note: "0% là đúng bằng MA50" },
  { key: "vs_ma200", label: "Giá so với MA200", short: "MA200", unit: "%", scale: 0.01, format: percentSigned, note: "Trống khi niêm yết chưa đủ 200 phiên" },
  { key: "rsi14", label: "RSI(14)", short: "RSI", unit: "điểm", scale: 1, format: oneDecimal, note: "Cách tính Wilder, từ 0 đến 100" },
  { key: "volume_spike", label: "Khối lượng đột biến", short: "KL đột biến", unit: "lần", scale: 1, format: ratio, note: "Khối lượng hôm nay / trung bình 20 phiên trước. Đầu phiên số này còn thấp" },
];

/** "1,5" hoặc "1.5" thành 1.5; ô trống hoặc không phải số thành null */
export function parseInput(text: string): number | null {
  const t = text.trim().replace(/\s/g, "").replace(",", ".");
  return t === "" || !Number.isFinite(Number(t)) ? null : Number(t);
}
export const toStored = (text: string, scale: number) => {
  const v = parseInput(text);
  return v == null ? null : Number((v * scale).toPrecision(12));
};
export const toInput = (stored: number | null, scale: number) =>
  stored == null ? "" : String(Number((stored / scale).toPrecision(12))).replace(".", ",");
