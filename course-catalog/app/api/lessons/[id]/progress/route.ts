import { NextRequest } from "next/server";
import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
export async function PUT(request: NextRequest, context: { params: Promise<{ id: string }> }) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ error: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const upstream = await fetch(`${API_URL}/lessons/${encodeURIComponent(id)}/progress`, { method: "PUT", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: await request.text(), cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
