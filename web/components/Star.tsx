"use client";
import { useState } from "react";
import { call } from "@/lib/api";

export function Star({ symbol, on, onChange }: { symbol: string; on: boolean; onChange: (on: boolean) => void }) {
  const [busy, setBusy] = useState(false);
  const toggle = async () => {
    setBusy(true);
    try {
      await call(`/watchlist/${symbol}`, { method: on ? "DELETE" : "PUT" });
      onChange(!on);
    } catch { /* giữ trạng thái cũ, thanh trạng thái sẽ báo mất kết nối */ } finally { setBusy(false); }
  };
  return (
    <button className="star" aria-pressed={on} disabled={busy} onClick={toggle}
      aria-label={on ? `Bỏ theo dõi ${symbol}` : `Theo dõi ${symbol}`}>{on ? "★" : "☆"}</button>
  );
}
