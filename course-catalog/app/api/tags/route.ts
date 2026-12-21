import { API_URL } from "@/lib/api";

export async function GET() {
  try {
    const response = await fetch(`${API_URL}/tags`, { cache: "no-store" });
    return new Response(response.body, { status: response.status, headers: { "Content-Type": response.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ detail: "The API is temporarily unavailable" }, { status: 503 });
  }
}
