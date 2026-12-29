"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { call, usePolling } from "@/lib/api";
import { day, time } from "@/lib/format";
import type { Status } from "@/lib/types";

const NAV = [["/", "Bảng giá"], ["/bo-loc", "Bộ lọc"], ["/hang-hoa", "Hàng hóa"], ["/tin-tuc", "Tin và nhận định"]] as const;

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { data: s, error } = usePolling<Status>("/status", 10_000);
  const logout = async () => { await call("/logout", { method: "POST" }); window.location.assign("/dang-nhap"); };
  return (
    <div className="shell">
      {s?.data_mode === "sample" && (
        <p className="sample" role="note"><strong>DỮ LIỆU MẪU.</strong> {path.startsWith("/hang-hoa") ? "Bảng giá cổ phiếu đang dùng số do máy sinh ra. Riêng giá hàng hóa ở trang này là số thật, nguồn ghi bên dưới." : path.startsWith("/tin-tuc") ? "Bảng giá đang dùng số do máy sinh ra. Riêng bài viết là nội dung bạn tự soạn và vẫn được giữ khi chuyển sang dữ liệu thật." : "Công ty và mọi con số do máy sinh ra, không dùng để đầu tư."}</p>
      )}
      <header className="top">
        <nav aria-label="Trang chính">
          {NAV.map(([href, label]) => (
            <Link key={href} href={href} aria-current={(href === "/" ? path === href : path.startsWith(href)) ? "page" : undefined}>{label}</Link>
          ))}
        </nav>
        <div className="status" aria-live="polite">
          {error ? <span className="warn">Mất kết nối: {error}</span> : s && (
            <>
              <span>Nguồn: {s.sources.map((x) => x.name).join(", ") || "chưa có"}</span>
              <span>Giá lúc {time(s.quotes_at)}</span>
              {s.stale ? <span className="warn">Chưa nhận giá mới, số đang hiện có thể đã cũ</span>
                : <span>{s.in_session ? "Trong phiên" : "Ngoài phiên"}</span>}
              <span>Lịch sử đến {day(s.synced_day)}</span>
            </>
          )}
        </div>
        <button className="quiet" onClick={logout}>Đăng xuất</button>
      </header>
      <main>{children}</main>
    </div>
  );
}
