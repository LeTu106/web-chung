"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Fragment, useState } from "react";
import { PostBody } from "@/components/PostBody";
import { Shell } from "@/components/Shell";
import { call, usePolling } from "@/lib/api";
import { day, minute } from "@/lib/format";
import { KINDS } from "@/lib/posts";
import type { Post } from "@/lib/types";

export default function PostPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: p, error } = usePolling<Post>(`/posts/${encodeURIComponent(id)}`, 60_000);
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState("");
  if (!p) return <Shell><p className="empty">{error ?? "Đang tải"}</p></Shell>;

  const remove = async () => {
    try { await call(`/posts/${p.id}`, { method: "DELETE" }); router.push("/tin-tuc"); }
    catch (e) { setFailed((e as Error).message); }
  };
  return (
    <Shell>
      <div className="scroll"><article className="column post">
        <p className="muted">{KINDS[p.kind]}{p.market_day && `, phiên ${day(p.market_day)}`}</p>
        <h1>{p.title}</h1>
        <p className="muted">
          {p.status === "draft" ? `Bản nháp, lưu lúc ${minute(p.updated_at)}` : `Đăng lúc ${minute(p.published_at)}`}
          {p.published_at && p.updated_at !== p.published_at && `, sửa lúc ${minute(p.updated_at)}`}
        </p>
        {p.symbols.length > 0 && <p>Mã: {p.symbols.map((s, i) => (
          <Fragment key={s}>{i > 0 && ", "}{p.known_symbols.includes(s) ? <Link className="strong" href={`/co-phieu/${s}`}>{s}</Link> : <strong>{s}</strong>}</Fragment>
        ))}</p>}
        <PostBody body={p.body} />
        <p className="muted source">
          Nguồn: {p.source_name || "chưa ghi"}{p.source_url && <> (<a href={p.source_url} target="_blank" rel="noopener noreferrer">xem bản gốc</a>)</>}. Số liệu lúc {minute(p.data_at)}.
        </p>
        <div className="actions">
          <Link className="secondary" href={`/tin-tuc/${p.id}/sua`}>Sửa bài</Link>
          {asking ? (
            <><span>Xóa hẳn bài này?</span><button className="secondary warn" onClick={remove}>Xóa hẳn</button><button className="quiet" onClick={() => setAsking(false)}>Giữ lại</button></>
          ) : <button className="quiet" onClick={() => setAsking(true)}>Xóa bài</button>}
        </div>
        {failed && <p className="warn" role="alert">{failed}</p>}
      </article></div>
    </Shell>
  );
}
