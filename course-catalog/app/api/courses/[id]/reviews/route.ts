import { API_URL } from "@/lib/api";
import { proxyAuthenticated } from "@/lib/bff";

export async function GET(_request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  try {
    const response = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/reviews`, { cache: "no-store" });
    return new Response(response.body, { status: response.status, headers: { "Content-Type": response.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ detail: "The API is temporarily unavailable" }, { status: 503 });
  }
}

export async function PUT(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/reviews/me`, { method: "PUT", contentType: "application/json" });
}
