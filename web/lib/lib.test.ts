import assert from "node:assert/strict";
import { test } from "node:test";
import { FIELDS, parseInput, toInput, toStored } from "./fields.ts";
import { billions, day, percentSigned, price, time, tone } from "./format.ts";

test("định dạng số theo kiểu Việt Nam", () => {
  assert.equal(price(25400), "25,40");
  assert.equal(price(null), "–");
  assert.equal(billions(1.25e9), "1,3");
  assert.equal(percentSigned(0.123), "+12,3%");
  assert.equal(percentSigned(-0.05), "-5,0%");
});
test("thời gian theo giờ Việt Nam", () => {
  assert.match(time("2026-12-29T15:00:00Z"), /22:00:00/);
  assert.equal(day("2026-12-29"), "29/12/2026");
});
test("màu bảng giá", () => {
  assert.equal(tone(107, 100, 107, 93), "ceil");
  assert.equal(tone(93, 100, 107, 93), "floor");
  assert.equal(tone(101, 100, 107, 93), "up");
  assert.equal(tone(99, 100, 107, 93), "down");
  assert.equal(tone(100, 100, 107, 93), "flat");
  assert.equal(tone(null, 100, 107, 93), "none");
});
test("ô nhập của bộ lọc", () => {
  assert.equal(parseInput("1,5"), 1.5);
  assert.equal(parseInput(" "), null);
  assert.equal(parseInput("abc"), null);
  assert.equal(toStored("15", 0.01), 0.15);
  assert.equal(toStored("10", 1e9), 1e10);
  for (const f of FIELDS) assert.equal(toInput(toStored("12,5", f.scale), f.scale), "12,5");
});
