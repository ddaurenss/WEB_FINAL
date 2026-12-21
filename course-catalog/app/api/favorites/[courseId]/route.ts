import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
async function request(method: "GET" | "POST" | "DELETE", context: { params: Promise<{ courseId: string }> }) {
  const token = await readToken(); if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { courseId } = await context.params;
  const upstream = await fetch(`${API_URL}/favorites/${encodeURIComponent(courseId)}`, { method, headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: upstream.status === 204 ? undefined : { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
export function GET(_request: Request, context: { params: Promise<{ courseId: string }> }) { return request("GET", context); }
export function POST(_request: Request, context: { params: Promise<{ courseId: string }> }) { return request("POST", context); }
export function DELETE(_request: Request, context: { params: Promise<{ courseId: string }> }) { return request("DELETE", context); }
