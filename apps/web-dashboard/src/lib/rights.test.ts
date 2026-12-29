import { expect, test } from "vitest";
import { canApprove, canEdit } from "@/lib/rights";
import type { Option } from "@/lib/types";

const option = (level: "low" | "high"): Option => ({
  action: { kind: "restart_service", title: "", reason: "", parameters: {} },
  risk: { level, score: 0.5, reasons: [] },
});

test("viewers cannot change anything", () => {
  expect(canEdit("viewer")).toBe(false);
  expect(canApprove("viewer", option("low"))).toBe(false);
});

test("high risk needs an admin", () => {
  expect(canApprove("operator", option("low"))).toBe(true);
  expect(canApprove("operator", option("high"))).toBe(false);
  expect(canApprove("admin", option("high"))).toBe(true);
});
