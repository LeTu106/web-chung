"use client";
import { useCallback, useEffect, useRef, useState } from "react";

export async function call<T>(path: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const res = await fetch("/api" + path, {
    method: init?.method ?? "GET",
    headers: init?.body === undefined ? undefined : { "content-type": "application/json" },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
  });
  if (res.status === 401 && path !== "/login") {
    window.location.assign("/dang-nhap");
    throw new Error("Cần đăng nhập");
  }
  if (!res.ok) {
    const detail = await res.json().then((d) => d.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : `Lỗi ${res.status}`);
  }
  return res.json();
}

/** Tải dữ liệu và tự làm mới. Tạm dừng khi thẻ trình duyệt bị ẩn. Lỗi thì giữ số cũ và báo lỗi. */
export function usePolling<T>(path: string, ms: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const live = useRef(true);
  const load = useCallback(async () => {
    try {
      const d = await call<T>(path);
      if (live.current) { setData(d); setError(null); }
    } catch (e) {
      if (live.current) setError((e as Error).message);
    }
  }, [path]);
  useEffect(() => {
    live.current = true;
    let timer: ReturnType<typeof setTimeout>;
    const loop = async () => {
      if (!document.hidden) await load();
      if (live.current) timer = setTimeout(loop, ms);
    };
    loop();
    return () => { live.current = false; clearTimeout(timer); };
  }, [load, ms]);
  return { data, error, reload: load, setData };
}
