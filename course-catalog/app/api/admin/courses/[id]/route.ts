import { API_URL } from "@/lib/api";
import { sameOriginFailure } from "@/lib/origin";
import { readToken } from "@/lib/session";

async function forward(request: Request, context: { params: Promise<{ id: string }> }, method: "PUT" | "DELETE") {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const upstream = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(method === "PUT" ? { "Content-Type": "application/json" } : {}) },
    ...(method === "PUT" ? { body: await request.text() } : {}),
    cache: "no-store",
  });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: upstream.status === 204 ? undefined : { "Content-Type": upstream.headers.get("content-type") ?? "application/problem+json" },
  });
}

export function PUT(request: Request, context: { params: Promise<{ id: string }> }) {
  return forward(request, context, "PUT");
}

export function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  return forward(request, context, "DELETE");
}
