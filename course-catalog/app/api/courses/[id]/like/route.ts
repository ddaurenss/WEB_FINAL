import { proxyAuthenticated } from "@/lib/bff";

export async function GET(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/like`);
}

export async function POST(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/like`, { method: "POST" });
}

export async function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/like`, { method: "DELETE" });
}
