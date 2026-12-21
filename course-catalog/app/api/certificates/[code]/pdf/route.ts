import { API_URL } from "@/lib/api";

export async function GET(_request: Request, context: { params: Promise<{ code: string }> }) {
  const { code } = await context.params;
  try {
    const upstream = await fetch(`${API_URL}/certificates/${encodeURIComponent(code)}/pdf`, { cache: "no-store" });
    const headers = new Headers({ "Cache-Control": "private, no-store" });
    for (const name of ["content-type", "content-disposition"]) {
      const value = upstream.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return Response.json({ detail: "The API is temporarily unavailable" }, { status: 503 });
  }
}
