import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
export async function GET(request: Request) {
  const token = await readToken(); if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const q = new URL(request.url).searchParams.get("q") ?? "";
  const upstream = await fetch(`${API_URL}/search?q=${encodeURIComponent(q)}`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
