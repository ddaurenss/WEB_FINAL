import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
export async function POST() {
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const response = await fetch(`${API_URL}/ws/ticket`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  return new Response(response.body, { status: response.status, headers: { "Content-Type": response.headers.get("content-type") ?? "application/json" } });
}
