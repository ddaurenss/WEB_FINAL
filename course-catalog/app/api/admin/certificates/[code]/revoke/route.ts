import { proxyAuthenticated } from "@/lib/bff";

export async function POST(request: Request, context: { params: Promise<{ code: string }> }) {
  const { code } = await context.params;
  return proxyAuthenticated(request, `/certificates/${encodeURIComponent(code)}/revoke`, { method: "POST" });
}
