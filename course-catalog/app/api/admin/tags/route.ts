import { proxyAuthenticated } from "@/lib/bff";

export async function POST(request: Request) {
  return proxyAuthenticated(request, "/tags", { method: "POST", contentType: "application/json" });
}
