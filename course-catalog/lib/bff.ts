import "server-only";
import { API_URL } from "@/lib/api";
import { sameOriginFailure } from "@/lib/origin";
import { readToken } from "@/lib/session";

export async function proxyAuthenticated(
  request: Request,
  apiPath: string,
  options: { method?: string; contentType?: string } = {},
): Promise<Response> {
  const method = options.method ?? request.method;
  if (!["GET", "HEAD"].includes(method)) {
    const rejected = sameOriginFailure(request);
    if (rejected) return rejected;
  }
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const headers = new Headers({ Authorization: `Bearer ${token}` });
  if (options.contentType) headers.set("Content-Type", options.contentType);
  else if (request.headers.get("content-type")) headers.set("Content-Type", request.headers.get("content-type")!);
  try {
    const upstream = await fetch(`${API_URL}${apiPath}`, {
      method,
      headers,
      body: ["GET", "HEAD"].includes(method) ? undefined : await request.text(),
      cache: "no-store",
    });
    const responseHeaders = new Headers({
      "Cache-Control": "no-store",
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
    });
    for (const name of ["content-disposition", "x-total-count", "accept-ranges", "content-range"]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: "The API is temporarily unavailable" }, { status: 503 });
  }
}
