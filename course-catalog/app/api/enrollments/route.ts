import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { sameOriginFailure } from "@/lib/origin";
export async function POST(request: Request) {
  const rejected = sameOriginFailure(request); if (rejected) return rejected;
  const token = await readToken();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401 });
  const payload = await request.json() as { courseId: string };
  const me = await fetch(`${API_URL}/me`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (!me.ok) return Response.json({ detail: "Session expired" }, { status: 401 });
  const user = await me.json() as { student_id: number | null };
  if (!user.student_id) return Response.json({ detail: "Student profile required" }, { status: 403 });
  const upstream = await fetch(`${API_URL}/enrollments`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({ courseId: payload.courseId, studentId: user.student_id }), cache: "no-store" });
  return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" } });
}
