import { API_URL } from "@/lib/api";
export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  const params = new URLSearchParams();
  for (const key of ["is_elective", "sort", "level", "page", "page_size", "tag", "q"]) { const value = query.get(key); if (value !== null) params.set(key, value); }
  const response = await fetch(`${API_URL}/courses${params.size ? `?${params}` : ""}`, { cache: "no-store" });
  const headers = new Headers({ "Content-Type": response.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" });
  const total = response.headers.get("x-total-count"); if (total) headers.set("X-Total-Count", total);
  return new Response(response.body, { status: response.status, headers });
}
