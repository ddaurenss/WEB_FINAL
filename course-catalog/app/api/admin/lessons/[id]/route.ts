import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
import { proxyAuthenticated } from "@/lib/bff";
export function GET(request: Request, context: { params: Promise<{ id: string }> }) {
  return context.params.then(({ id }) => proxyAuthenticated(request, `/lessons/${encodeURIComponent(id)}`));
}
async function send(request: Request, context: { params: Promise<{ id: string }> }, method: string) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken(); if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const upstream = await fetch(`${API_URL}/lessons/${encodeURIComponent(id)}`, { method, headers: { Authorization: `Bearer ${token}`, ...(method === "PUT" ? { "Content-Type": "application/json" } : {}) }, ...(method === "PUT" ? { body: await request.text() } : {}), cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
export function PUT(request: Request, context: { params: Promise<{ id: string }> }) { return send(request, context, "PUT"); }
export function DELETE(request: Request, context: { params: Promise<{ id: string }> }) { return send(request, context, "DELETE"); }
