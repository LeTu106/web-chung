import type { Commodity, Effect } from "./types.ts";

export const EFFECTS: Record<Effect, { label: string; note: string }> = {
  up: { label: "Có lợi", note: "Giá hàng hóa tăng thường có lợi cho doanh nghiệp" },
  down: { label: "Bất lợi", note: "Giá hàng hóa tăng thường làm chi phí tăng" },
  mixed: { label: "Hai chiều", note: "Tác động tùy thời điểm hoặc không rõ" },
};

/** Giá hàng hóa có độ lớn rất khác nhau: 0,33 USD/kg đến 4.000 USD/ounce */
export function amount(x: number | null | undefined): string {
  if (x == null || !Number.isFinite(x)) return "–";
  const digits = x >= 1000 ? 0 : x >= 10 ? 1 : 2;
  return new Intl.NumberFormat("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(x);
}

/** Kỳ của số liệu: ngày cụ thể, hoặc bình quân tháng */
export function period(c: Pick<Commodity, "day" | "daily">): string {
  if (!c.day) return "–";
  const [y, m, d] = c.day.slice(0, 10).split("-");
  return c.daily ? `${d}/${m}/${y}` : `TB tháng ${m}/${y}`;
}
