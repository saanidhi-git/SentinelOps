import { expect, test } from "vitest";
import { ago, minutesLeft, percent, words } from "@/lib/format";

const NOW = Date.parse("2026-01-02T12:00:00Z");

test("names become readable", () => {
  expect(words("out_of_memory")).toBe("Out of memory");
});

test("times are rounded down", () => {
  expect(ago("2026-01-02T11:59:30Z", NOW)).toBe("just now");
  expect(ago("2026-01-02T11:01:00Z", NOW)).toBe("59 min ago");
  expect(ago("2026-01-01T12:00:00Z", NOW)).toBe("24 h ago");
  expect(ago("2025-12-30T12:00:00Z", NOW)).toBe("3 days ago");
});

test("time left is never negative", () => {
  expect(minutesLeft("2026-01-02T12:00:30Z", NOW)).toBe(1);
  expect(minutesLeft("2026-01-02T11:00:00Z", NOW)).toBe(0);
});

test("shares become percent", () => {
  expect(percent(0.875)).toBe("88%");
});
