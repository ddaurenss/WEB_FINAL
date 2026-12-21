import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
export async function POST(_request: Request, context: { params: Promise<{ id: string }> }) {
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  const upstream = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/like`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
