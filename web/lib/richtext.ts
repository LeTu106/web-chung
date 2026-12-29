/** Định dạng bài viết: "## " là đề mục, "- " là gạch đầu dòng, **đậm**, liên kết https tự nhận. Không nhận mã HTML. */
export type Inline = { text: string; bold?: boolean; href?: string };
export type Block = { type: "heading" | "paragraph" | "list"; lines: Inline[][] };

export function inline(line: string): Inline[] {
  const out: Inline[] = [];
  for (const part of line.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s<>"*]+)/)) {
    if (!part) continue;
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) out.push({ text: part.slice(2, -2), bold: true });
    else if (/^https?:\/\//.test(part)) {
      const href = part.replace(/[.,;:!?)\]]+$/, "");
      out.push({ text: href, href });
      if (href !== part) out.push({ text: part.slice(href.length) });
    } else out.push({ text: part });
  }
  return out;
}

export function parseBody(body: string): Block[] {
  const blocks: Block[] = [];
  let open: Block | null = null;
  for (const raw of body.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) { open = null; continue; }
    const heading = /^#{1,3}\s+(.+)/.exec(line), item = /^[-•*]\s+(.+)/.exec(line);
    const type = heading ? "heading" : item ? "list" : "paragraph";
    const parts = inline(heading?.[1] ?? item?.[1] ?? line);
    if (open && open.type === type && !heading) open.lines.push(parts);
    else blocks.push((open = { type, lines: [parts] }));
  }
  return blocks;
}

/** Đoạn trích cho danh sách bài, bỏ đề mục và ký hiệu định dạng */
export const plain = (body: string) => body.replace(/^\s*#{1,3}\s.*$/gm, "").replace(/^\s*[-•*]\s+/gm, "").replace(/\*\*/g, "").replace(/\s+/g, " ").trim();
