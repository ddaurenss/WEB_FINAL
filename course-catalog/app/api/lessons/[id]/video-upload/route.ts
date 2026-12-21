import { NextRequest } from "next/server";
import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export async function PUT(request: NextRequest, context: { params: Promise<{ id: string }> }) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const init = { method: "PUT", headers: { Authorization: `Bearer ${token}`, "Content-Type": request.headers.get("content-type") ?? "application/octet-stream" }, body: request.body, duplex: "half" } as RequestInit & { duplex: "half" };
  const upstream = await fetch(`${API_URL}/lessons/${encodeURIComponent(id)}/video`, init);
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
