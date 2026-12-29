const nf = (min: number, max = min) => new Intl.NumberFormat("vi-VN", { minimumFractionDigits: min, maximumFractionDigits: max });
const n0 = nf(0), n1 = nf(1), n2 = nf(2);
const TZ = "Asia/Ho_Chi_Minh";
export const EMPTY = "–";
type N = number | null | undefined;
const show = (x: N, f: (x: number) => string) => (x == null || !Number.isFinite(x) ? EMPTY : f(x));
const signed = (x: number, text: string) => (x > 0 ? "+" + text : text);

/** Giá: đồng sang nghìn đồng */
export const price = (x: N) => show(x, (v) => n2.format(v / 1000));
export const priceChange = (x: N) => show(x, (v) => signed(v, n2.format(v / 1000)));
/** Giá trị: đồng sang tỷ đồng */
export const billions = (x: N) => show(x, (v) => (Math.abs(v) >= 1e11 ? n0 : n1).format(v / 1e9));
export const billionsSigned = (x: N) => show(x, (v) => signed(v, n1.format(v / 1e9)));
export const integer = (x: N) => show(x, (v) => n0.format(v));
export const ratio = (x: N) => show(x, (v) => n2.format(v));
export const oneDecimal = (x: N) => show(x, (v) => n1.format(v));
/** 0.05 thành 5,0% */
export const percent = (x: N) => show(x, (v) => n1.format(v * 100) + "%");
export const percentSigned = (x: N) => show(x, (v) => signed(v, n1.format(v * 100) + "%"));

export const time = (iso: string | null | undefined) =>
  iso ? new Intl.DateTimeFormat("vi-VN", { timeZone: TZ, hour: "2-digit", minute: "2-digit", second: "2-digit", day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date(iso)) : EMPTY;
/** Giờ và phút, dùng cho bài viết */
export const minute = (iso: string | null | undefined) =>
  iso ? new Intl.DateTimeFormat("vi-VN", { timeZone: TZ, hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date(iso)) : EMPTY;
/** Giá trị cho ô nhập ngày giờ. Ô nhập luôn hiểu theo giờ Việt Nam (UTC+7, không đổi giờ mùa), dù máy đặt múi giờ khác. */
export const toLocalInput = (iso: string | null) => (iso ? new Date(Date.parse(iso) + 7 * 3600_000).toISOString().slice(0, 16) : "");
export const fromLocalInput = (value: string) => (value ? `${value.slice(0, 16)}:00+07:00` : null);

/** Ngày dạng YYYY-MM-DD, không đổi múi giờ */
export const day = (iso: string | null | undefined) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : EMPTY);

export const boardName = (board: string, segment: string | null) =>
  board === "UPCOM" ? "UPCoM" : segment === "PRIME" ? "HOSE, Bảng Chính" : segment === "STANDARD" ? "HOSE, Bảng Tiêu chuẩn" : board;

export type Tone = "ceil" | "floor" | "up" | "down" | "flat" | "none";
/** Màu theo quy ước bảng giá Việt Nam */
export function tone(p: N, ref: N, ceiling: N, floor: N): Tone {
  if (p == null || ref == null) return "none";
  if (ceiling != null && p >= ceiling) return "ceil";
  if (floor != null && p <= floor) return "floor";
  return p > ref ? "up" : p < ref ? "down" : "flat";
}
