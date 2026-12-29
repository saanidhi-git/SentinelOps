import { expect, test } from "vitest";
import { apiAddress, isOwnPage } from "@/lib/server";

test("allowed paths are passed on", () => {
  expect(apiAddress(["incidents", "1", "status"], "?a=b")).toBe(
    "http://localhost:8000/incidents/1/status?a=b",
  );
  expect(apiAddress(["auth", "me"], "")).toBe("http://localhost:8000/auth/me");
});

test.each([
  [["auth", "login"]], // its answer contains the token
  [["auth", "users"]],
  [["audit"]],
  [["incidents", "..", "auth", "login"]],
  [["incidents", ""]],
  [[]],
])("%j is refused", (segments) => {
  expect(apiAddress(segments, "")).toBeNull();
});

test("a slash inside a segment stays inside it", () => {
  expect(apiAddress(["incidents", "../auth/login"], "")).toBe(
    "http://localhost:8000/incidents/..%2Fauth%2Flogin",
  );
});

test("only our own pages may change something", () => {
  const from = (origin?: string) =>
    new Headers({ host: "ops.test:3000", ...(origin && { origin }) });
  expect(isOwnPage(from("http://ops.test:3000"))).toBe(true);
  expect(isOwnPage(from("http://evil.test"))).toBe(false);
  expect(isOwnPage(from("http://ops.test:3000.evil.test"))).toBe(false);
  expect(isOwnPage(from("null"))).toBe(false);
  expect(isOwnPage(from())).toBe(false);
});
