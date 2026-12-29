import { cookies } from "next/headers";
import { API_URL, TOKEN_COOKIE, errorResponse, isOwnPage } from "@/lib/server";

/** Sign in. The token goes into a cookie that scripts in the page cannot read. */
export async function POST(request: Request): Promise<Response> {
  if (!isOwnPage(request.headers)) return errorResponse(403, "Wrong origin");
  let answer: Response;
  try {
    answer = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: await request.text(),
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    return errorResponse(502, "The API cannot be reached");
  }
  if (!answer.ok) return new Response(answer.body, { status: answer.status });
  const { access_token, expires_in } = await answer.json();
  const secure =
    new URL(request.url).protocol === "https:" ||
    request.headers.get("x-forwarded-proto") === "https";
  (await cookies()).set(TOKEN_COOKIE, access_token, {
    httpOnly: true,
    sameSite: "strict",
    secure,
    path: "/",
    maxAge: expires_in,
  });
  return new Response(null, { status: 204 });
}

export async function DELETE(request: Request): Promise<Response> {
  if (!isOwnPage(request.headers)) return errorResponse(403, "Wrong origin");
  (await cookies()).delete(TOKEN_COOKIE);
  return new Response(null, { status: 204 });
}
