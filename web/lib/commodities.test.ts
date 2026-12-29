import assert from "node:assert/strict";
import { test } from "node:test";
import { amount, period } from "./commodities.ts";

test("giá hàng hóa theo độ lớn", () => {
  assert.equal(amount(4012.6), "4.013");
  assert.equal(amount(64.25), "64,3");
  assert.equal(amount(0.334), "0,33");
  assert.equal(amount(null), "–");
});
test("kỳ số liệu", () => {
  assert.equal(period({ day: "2026-11-01", daily: false }), "TB tháng 11/2026");
  assert.equal(period({ day: "2026-12-21", daily: true }), "21/12/2026");
  assert.equal(period({ day: null, daily: false }), "–");
});
