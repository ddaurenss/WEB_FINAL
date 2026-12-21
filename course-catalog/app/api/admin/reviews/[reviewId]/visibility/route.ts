import { proxyAuthenticated } from "@/lib/bff";

export async function PATCH(request: Request, context: { params: Promise<{ reviewId: string }> }) {
  const { reviewId } = await context.params;
  const query = new URL(request.url).search;
  return proxyAuthenticated(request, `/reviews/${encodeURIComponent(reviewId)}/visibility${query}`, { method: "PATCH" });
}
