import Link from "next/link";
import { day, minute } from "@/lib/format";
import { KINDS } from "@/lib/posts";
import { plain } from "@/lib/richtext";
import type { PostRow } from "@/lib/types";

export function PostList({ rows }: { rows: PostRow[] }) {
  return (
    <ul className="posts">
      {rows.map((p) => (
        <li key={p.id}>
          <p className="muted">
            {KINDS[p.kind]}{p.market_day && `, phiên ${day(p.market_day)}`}{p.symbols.length > 0 && <strong className="tickers">{p.symbols.join(", ")}</strong>}
          </p>
          <h3><Link href={`/tin-tuc/${p.id}`}>{p.title}</Link></h3>
          {p.excerpt && <p className="excerpt">{plain(p.excerpt)}</p>}
          <p className="muted note">
            {p.status === "draft" ? `Bản nháp, lưu lúc ${minute(p.updated_at)}`
              : `Đăng lúc ${minute(p.published_at)}. Nguồn: ${p.source_name}, số liệu lúc ${minute(p.data_at)}`}
          </p>
        </li>
      ))}
    </ul>
  );
}
