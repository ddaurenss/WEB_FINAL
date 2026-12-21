import "server-only";

export function problemResponse(status: number, slug: string, title: string, detail: string, path: string): Response {
  return Response.json(
    { type: `https://example.com/problems/${slug}`, title, status, detail, instance: path },
    { status, headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" } },
  );
}

export function sameOriginFailure(request: Request): Response | null {
  const expected = new URL(process.env.FRONTEND_ORIGIN ?? process.env.RENDER_EXTERNAL_URL ?? request.url).origin;
  const actual = request.headers.get("origin");
  if (actual === expected) return null;
  return problemResponse(403, "cross-origin-request", "Forbidden", "A same-origin request is required", new URL(request.url).pathname);
}
