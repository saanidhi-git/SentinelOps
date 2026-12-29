import { cookies } from "next/headers";
import { TOKEN_COOKIE, apiAddress, errorResponse, isOwnPage } from "@/lib/server";

type Context = { params: Promise<{ path: string[] }> };

/** Pass a request on to the API and add the login token. */
async function forward(request: Request, { params }: Context): Promise<Response> {
  if (request.method !== "GET" && !isOwnPage(request.headers)) {
    return errorResponse(403, "Wrong origin");
  }
  const address = apiAddress((await params).path, new URL(request.url).search);
  if (!address) return errorResponse(404, "Not found");
  const token = (await cookies()).get(TOKEN_COOKIE)?.value;
  if (!token) return errorResponse(401, "Sign in first");

  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  let body: string | undefined;
  if (request.method !== "GET") {
    body = (await request.text()) || undefined;
    if (body) headers["Content-Type"] = "application/json";
  }
  try {
    const answer = await fetch(address, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      // Longer than the API waits for the receiver of an approved action.
      signal: AbortSignal.timeout(60_000),
    });
    return new Response(answer.body, {
      status: answer.status,
      headers: {
        "Content-Type": answer.headers.get("content-type") ?? "application/octet-stream",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    // After an approval this can mean "maybe done", so the page loads the state again.
    return errorResponse(502, "The API did not answer");
  }
}

export { forward as GET, forward as PATCH, forward as POST, forward as PUT };
