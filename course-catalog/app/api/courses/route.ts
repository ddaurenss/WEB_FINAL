import { API_URL } from "@/lib/api";
export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  const params = new URLSearchParams();
  for (const key of ["is_elective", "sort", "level", "page", "page_size", "tag", "q"]) { const value = query.get(key); if (value !== null) params.set(key, value); }
  let response: Response;
  try {
    response = await fetch(`${API_URL}/courses${params.size ? `?${params}` : ""}`, {
      cache: "no-store", signal: AbortSignal.timeout(5000),
    });
  } catch {
    return Response.json({ type: "about:blank", title: "Service Unavailable", status: 503,
      detail: "Каталог временно недоступен." }, {
      status: 503, headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" },
    });
  }
  const headers = new Headers({ "Content-Type": response.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" });
  const total = response.headers.get("x-total-count"); if (total) headers.set("X-Total-Count", total);
  return new Response(response.body, { status: response.status, headers });
}
