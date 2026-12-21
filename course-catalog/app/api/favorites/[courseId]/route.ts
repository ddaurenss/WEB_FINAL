import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
async function request(method: "GET" | "POST" | "DELETE", incoming: Request, context: { params: Promise<{ courseId: string }> }) {
  if (method !== "GET") { const rejected = sameOriginFailure(incoming); if (rejected) return rejected; }
  const token = await readToken(); if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { courseId } = await context.params;
  const upstream = await fetch(`${API_URL}/favorites/${encodeURIComponent(courseId)}`, { method, headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: upstream.status === 204 ? undefined : { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
export function GET(incoming: Request, context: { params: Promise<{ courseId: string }> }) { return request("GET", incoming, context); }
export function POST(incoming: Request, context: { params: Promise<{ courseId: string }> }) { return request("POST", incoming, context); }
export function DELETE(incoming: Request, context: { params: Promise<{ courseId: string }> }) { return request("DELETE", incoming, context); }
