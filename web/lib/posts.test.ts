import assert from "node:assert/strict";
import { test } from "node:test";
import { fromLocalInput, minute, toLocalInput } from "./format.ts";
import { inline, parseBody, plain } from "./richtext.ts";

test("ô ngày giờ luôn theo giờ Việt Nam", () => {
  assert.equal(toLocalInput("2026-12-29T18:30:00Z"), "2026-12-30T01:30");
  assert.equal(fromLocalInput("2026-12-30T01:30"), "2026-12-30T01:30:00+07:00");
  assert.equal(toLocalInput(fromLocalInput("2026-12-30T01:30")), "2026-12-30T01:30");
  assert.equal(fromLocalInput(""), null);
  assert.match(minute("2026-12-29T18:30:00Z"), /01:30.*30\/12\/2026/);
});
test("định dạng bài viết", () => {
  const blocks = parseBody("## Diễn biến\nDòng một\ndòng hai\n\n- a\n- **b**\nCuối");
  assert.deepEqual(blocks.map((b) => [b.type, b.lines.length]), [["heading", 1], ["paragraph", 2], ["list", 2], ["paragraph", 1]]);
  assert.deepEqual(blocks[2].lines[1], [{ text: "b", bold: true }]);
  assert.equal(plain("## Diễn biến\n- **b** 1.280,5"), "b 1.280,5");
});
test("liên kết an toàn, không nhận HTML và số âm không thành gạch đầu dòng", () => {
  assert.deepEqual(inline("Xem https://hsx.vn/a."), [{ text: "Xem " }, { text: "https://hsx.vn/a", href: "https://hsx.vn/a" }, { text: "." }]);
  assert.deepEqual(inline("javascript:alert(1) <b>x</b>"), [{ text: "javascript:alert(1) <b>x</b>" }]);
  assert.equal(parseBody("-1,2% so với hôm qua")[0].type, "paragraph");
});
