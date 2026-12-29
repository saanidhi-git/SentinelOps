/** Used only on the server. The browser never sees the API's address or the login token. */

export const API_URL = process.env.API_URL ?? "http://localhost:8000";
export const TOKEN_COOKIE = "sentinelops_token";

const ALLOWED = new Set(["incidents", "investigations", "approvals", "reviews"]);

/** The API address for a path the browser asked for, or null if it may not be reached. */
export function apiAddress(segments: string[], search: string): string | null {
  const [first] = segments;
  if (!first || (!ALLOWED.has(first) && segments.join("/") !== "auth/me")) return null;
  if (segments.some((segment) => segment === "." || segment === ".." || segment === "")) return null;
  return `${API_URL}/${segments.map(encodeURIComponent).join("/")}${search}`;
}

/** Another website can send requests from a visitor's browser, but cannot fake this header. */
export function isOwnPage(headers: Headers): boolean {
  const origin = headers.get("origin");
  if (!origin) return false;
  try {
    return new URL(origin).host === headers.get("host");
  } catch {
    return false;
  }
}

export function errorResponse(status: number, message: string): Response {
  return Response.json({ error: { code: "dashboard_error", message } }, { status });
}
