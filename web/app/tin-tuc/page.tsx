"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PostList } from "@/components/PostList";
import { Shell } from "@/components/Shell";
import { usePolling } from "@/lib/api";
import type { PostRow } from "@/lib/types";

const TABS = [["", "Tất cả"], ["kind=market", "Nhận định thị trường"], ["kind=company", "Tin doanh nghiệp"], ["status=draft", "Bản nháp"]] as const;
const PAGE = 30;

export default function PostsPage() {
  const [tab, setTab] = useState("");
  const [query, setQuery] = useState("");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(PAGE);
  useEffect(() => { const t = setTimeout(() => { setQ(query.trim()); setLimit(PAGE); }, 300); return () => clearTimeout(t); }, [query]);
  const path = `/posts?${tab}&limit=${limit}&q=${encodeURIComponent(q)}`;
  const { data, error } = usePolling<{ rows: PostRow[]; more: boolean }>(path, 60_000);

  return (
    <Shell>
      <div className="bar">
        <h1>Tin và nhận định</h1>
        <div className="tabs" role="group" aria-label="Loại bài">
          {TABS.map(([id, label]) => <button key={id} aria-pressed={tab === id} onClick={() => { setTab(id); setLimit(PAGE); }}>{label}</button>)}
        </div>
        <input type="search" placeholder="Tìm mã hoặc từ khóa" aria-label="Tìm mã hoặc từ khóa" maxLength={100} value={query} onChange={(e) => setQuery(e.target.value)} />
        <Link className="primary write" href="/tin-tuc/viet">Viết bài</Link>
      </div>
      <div className="scroll"><div className="column">
        {error && <p className="warn" role="alert">{error}</p>}
        {data && data.rows.length > 0 && <PostList rows={data.rows} />}
        {data?.rows.length === 0 && <p className="empty">{q ? "Không có bài phù hợp." : tab === "status=draft" ? "Không có bản nháp nào." : "Chưa có bài nào. Bấm Viết bài để đăng bài đầu tiên."}</p>}
        {!data && !error && <p className="empty">Đang tải</p>}
        {data?.more && limit < 500 && <button className="secondary" onClick={() => setLimit((n) => Math.min(500, n + PAGE))}>Xem thêm bài cũ</button>}
      </div></div>
    </Shell>
  );
}
