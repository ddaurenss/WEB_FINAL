import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";

export async function GET(_request: Request, context: { params: Promise<{ id: string }> }) {
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const { id } = await context.params;
  try {
    const upstream = await fetch(`${API_URL}/lessons/${encodeURIComponent(id)}/poster`, {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
    });
    return new Response(upstream.body, { status: upstream.status, headers: {
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
      "Cache-Control": "private, no-store",
    } });
  } catch {
    return Response.json({ detail: "The API is temporarily unavailable" }, { status: 503 });
  }
}
