import { proxyAuthenticated } from "@/lib/bff";

export async function PUT(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/tags`, { method: "PUT", contentType: "application/json" });
}
