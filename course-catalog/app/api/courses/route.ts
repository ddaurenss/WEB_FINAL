import { API_URL } from "@/lib/api";
export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  const params = new URLSearchParams();
  for (const key of ["is_elective", "sort", "level", "page", "page_size"]) { const value = query.get(key); if (value !== null) params.set(key, value); }
  const response = await fetch(`${API_URL}/courses${params.size ? `?${params}` : ""}`, { cache: "no-store" });
  return new Response(response.body, { status: response.status, headers: { "Content-Type": response.headers.get("content-type") ?? "application/json" } });
}
