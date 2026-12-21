import { API_URL } from "@/lib/api";
import { sameOriginFailure } from "@/lib/origin";
import { readToken } from "@/lib/session";

export async function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const upstream = await fetch(`${API_URL}/enrollments/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: upstream.status === 204 ? undefined : { "Content-Type": upstream.headers.get("content-type") ?? "application/problem+json" },
  });
}
