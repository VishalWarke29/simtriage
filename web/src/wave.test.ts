import { expect, test } from "vitest";
import { bitPath, segments } from "./wave";

test("segments fill the whole window without gaps", () => {
  const parts = segments([[0, "0"], [30, "1"], [70, "0"]], 0, 100);
  expect(parts).toEqual([
    { from: 0, to: 30, value: "0" },
    { from: 30, to: 70, value: "1" },
    { from: 70, to: 100, value: "0" },
  ]);
});

test("a repeated value makes one segment", () => {
  expect(segments([[0, "5"], [10, "5"], [20, "6"]], 0, 40)).toHaveLength(2);
});

test("changes outside the window are cut off", () => {
  expect(segments([[0, "0"], [50, "1"], [200, "0"]], 20, 100)).toEqual([
    { from: 20, to: 50, value: "0" },
    { from: 50, to: 100, value: "1" },
  ]);
});

test("an unknown bit is drawn between high and low", () => {
  expect(bitPath([{ from: 0, to: 10, value: "x" }], (t) => t, 0, 10)).toBe("M0 5L10 5");
});
