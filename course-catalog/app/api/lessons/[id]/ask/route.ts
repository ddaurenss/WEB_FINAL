import { proxyAuthenticated } from "@/lib/bff";

export async function POST(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/lessons/${encodeURIComponent(id)}/ask`, { method: "POST", contentType: "application/json" });
}
