import { proxyAuthenticated } from "@/lib/bff";

export async function GET(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyAuthenticated(request, `/courses/${encodeURIComponent(id)}/reviews/me`);
}
