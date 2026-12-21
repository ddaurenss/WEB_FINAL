import { NextRequest } from "next/server";
import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
export const dynamic = "force-dynamic";
export async function GET(request: NextRequest, context: { params: Promise<{ id: string }> }) {
  const token = await readToken();
  if (!token) return new Response("Authentication required", { status: 401 });
  const { id } = await context.params;
  const range = request.headers.get("range");
  const upstream = await fetch(`${API_URL}/lessons/${encodeURIComponent(id)}/video`, { headers: { Authorization: `Bearer ${token}`, ...(range ? { Range: range } : {}) }, cache: "no-store" });
  const headers = new Headers();
  for (const name of ["content-type", "content-length", "content-range", "accept-ranges", "cache-control", "x-content-type-options"]) {
    const value = upstream.headers.get(name); if (value) headers.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers });
}
