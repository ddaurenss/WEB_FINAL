import { proxyAuthenticated } from "@/lib/bff";

export async function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/tags/${encodeURIComponent(id)}`, { method: "DELETE" });
}
