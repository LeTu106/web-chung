"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PostBody } from "@/components/PostBody";
import { day, fromLocalInput, toLocalInput } from "@/lib/format";
import { KINDS, savePost } from "@/lib/posts";
import type { PostInput, PostKind } from "@/lib/types";

const dailyTitle = (d: string | null) => `Nhận định thị trường ngày ${day(d)}`;

/** Thời điểm số liệu để trống cho người viết tự điền, vì máy không biết số liệu lấy lúc nào */
export function blankPost(kind: PostKind): PostInput {
  const today = toLocalInput(new Date().toISOString()).slice(0, 10);
  return { kind, status: "draft", title: kind === "market" ? dailyTitle(today) : "", body: "", symbols: [], market_day: today, source_name: "", source_url: "", data_at: null };
}

type Form = { post: PostInput; symbols: string };
const toForm = (p: PostInput): Form => ({ post: p, symbols: p.symbols.join(", ") });

/** Phần đang viết được chép vào trình duyệt sau mỗi lần gõ, nên không mất khi lỡ đóng trang hay hết phiên đăng nhập. */
export function PostEditor({ id, initial, version }: { id: number | null; initial: PostInput; version: string }) {
  const router = useRouter();
  const key = `bai-viet-${id ?? "moi"}`;
  const [form, setForm] = useState(() => toForm(initial));
  const [restored, setRestored] = useState(false);
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const p = form.post;

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(key) ?? "null");
      if (saved?.version === version && saved.form?.post) { setForm(saved.form); setRestored(true); }
    } catch { /* bản lưu tạm hỏng thì bỏ qua */ }
  }, [key, version]);

  const change = (next: Form) => {
    setForm(next); setError("");
    try { localStorage.setItem(key, JSON.stringify({ version, form: next })); } catch { /* trình duyệt không cho lưu tạm */ }
  };
  const forget = () => { try { localStorage.removeItem(key); } catch { /* như trên */ } };
  const set = (patch: Partial<PostInput>) => change({ ...form, post: { ...p, ...patch } });
  const setDay = (d: string | null) => set({ market_day: d, ...(p.title === dailyTitle(p.market_day) && d ? { title: dailyTitle(d) } : {}) });
  const setKind = (kind: PostKind) =>
    set({ kind, ...(kind === "market" ? (p.title ? {} : { title: dailyTitle(p.market_day) }) : p.title === dailyTitle(p.market_day) ? { title: "" } : {}) });

  const save = async (status: PostInput["status"]) => {
    setBusy(true); setError("");
    try {
      const symbols = form.symbols.split(/[\s,;]+/).filter(Boolean);
      const saved = await savePost(id, { ...p, symbols, status });
      forget();
      router.push(`/tin-tuc/${saved.id}`);
    } catch (e) { setError((e as Error).message); setBusy(false); }
  };

  // Nút đăng không phải nút gửi biểu mẫu, để bấm Enter trong ô nhập không lỡ đăng bài
  return (
    <form className="editor" onSubmit={(e) => e.preventDefault()}>
      <div className="section-head">
        <h1>{id ? "Sửa bài" : "Viết bài mới"}</h1>
        <div className="tabs" role="group" aria-label="Loại bài">
          {(Object.keys(KINDS) as PostKind[]).map((k) => <button type="button" key={k} aria-pressed={p.kind === k} onClick={() => setKind(k)}>{KINDS[k]}</button>)}
        </div>
      </div>
      {restored && (
        <p className="restored" role="status">Đã khôi phục phần bạn đang viết dở.{" "}
          <button type="button" onClick={() => { forget(); setForm(toForm(initial)); setRestored(false); }}>Bỏ phần này</button></p>
      )}
      <label>Tiêu đề<input value={p.title} maxLength={200} onChange={(e) => set({ title: e.target.value })} /></label>
      <div className="fields">
        {p.kind === "market" && <label>Ngày giao dịch<input type="date" value={p.market_day ?? ""} onChange={(e) => setDay(e.target.value || null)} /></label>}
        <label>{p.kind === "company" ? "Mã cổ phiếu" : "Mã nhắc tới (không bắt buộc)"}
          <input value={form.symbols} placeholder="Ví dụ: FPT, HPG" onChange={(e) => change({ ...form, symbols: e.target.value })} /></label>
      </div>
      <div className="field">
        <div className="section-head"><label htmlFor="noi-dung">Nội dung</label>
          <div className="tabs" role="group" aria-label="Chế độ soạn">
            <button type="button" aria-pressed={!preview} onClick={() => setPreview(false)}>Soạn</button>
            <button type="button" aria-pressed={preview} onClick={() => setPreview(true)}>Xem trước</button>
          </div></div>
        {preview ? <div className="preview">{p.body.trim() ? <PostBody body={p.body} /> : <p className="muted">Chưa có nội dung</p>}</div>
          : <textarea id="noi-dung" rows={16} maxLength={50000} aria-describedby="dinh-dang" value={p.body} onChange={(e) => set({ body: e.target.value })} />}
        <small id="dinh-dang">Đầu dòng gõ ## để tạo đề mục, gõ - để tạo gạch đầu dòng. Đặt chữ giữa **hai dấu sao** để in đậm.</small>
      </div>
      <div className="fields">
        <label>Nguồn<input value={p.source_name} maxLength={300} placeholder="Ví dụ: Công bố thông tin trên HOSE" onChange={(e) => set({ source_name: e.target.value })} /></label>
        <label>Liên kết nguồn (không bắt buộc)<input type="url" inputMode="url" value={p.source_url} maxLength={1000} placeholder="https://" onChange={(e) => set({ source_url: e.target.value })} /></label>
        <label>Số liệu lúc (giờ Việt Nam)<input type="datetime-local" value={toLocalInput(p.data_at)} onChange={(e) => set({ data_at: fromLocalInput(e.target.value) })} /></label>
      </div>
      {error && <p className="warn" role="alert">{error}</p>}
      <div className="actions">
        <button type="button" className="primary" disabled={busy} onClick={() => save("published")}>{initial.status === "published" ? "Cập nhật bài" : "Đăng bài"}</button>
        <button type="button" className="secondary" disabled={busy} onClick={() => save("draft")}>{initial.status === "published" ? "Gỡ về bản nháp" : "Lưu nháp"}</button>
      </div>
    </form>
  );
}
