import { proxyAuthenticated } from "@/lib/bff";

export async function GET(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/lessons/${encodeURIComponent(id)}/position`);
}

export async function PUT(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/lessons/${encodeURIComponent(id)}/position`, { method: "PUT", contentType: "application/json" });
}
