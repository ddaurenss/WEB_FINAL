import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
import { publicWebSocketUrl } from "@/lib/public-websocket";
export async function POST(request: Request) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const response = await fetch(`${API_URL}/ws/ticket`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (response.ok) {
    const body = await response.json() as { ticket: string };
    return Response.json({ ...body, wsUrl: publicWebSocketUrl() }, { headers: { "Cache-Control": "no-store" } });
  }
  return new Response(response.body, { status: response.status, headers: { "Content-Type": response.headers.get("content-type") ?? "application/json" } });
}
