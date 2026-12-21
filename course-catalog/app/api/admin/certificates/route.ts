import { proxyAuthenticated } from "@/lib/bff";

export async function GET(request: Request) {
  return proxyAuthenticated(request, "/admin/certificates");
}
