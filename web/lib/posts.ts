import { call } from "./api.ts";
import type { Post, PostInput } from "./types.ts";

export const KINDS = { market: "Nhận định thị trường", company: "Tin doanh nghiệp" } as const;

export const savePost = (id: number | null, body: PostInput) =>
  call<{ id: number }>(id ? `/posts/${id}` : "/posts", { method: id ? "PUT" : "POST", body });

export const toInput = (p: Post): PostInput => ({
  kind: p.kind, status: p.status, title: p.title, body: p.body, symbols: p.symbols, market_day: p.market_day,
  source_name: p.source_name, source_url: p.source_url, data_at: p.data_at,
});
