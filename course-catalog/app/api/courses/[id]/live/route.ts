import { API_URL } from "@/lib/api";
export async function GET(_request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  const [courseResponse, statsResponse] = await Promise.all([fetch(`${API_URL}/courses/${encodeURIComponent(id)}`, { cache: "no-store" }), fetch(`${API_URL}/stats/courses`, { cache: "no-store" })]);
  if (!courseResponse.ok || !statsResponse.ok) return Response.json({ detail: "Course unavailable" }, { status: 503 });
  const course = await courseResponse.json() as { likes: number };
  const stats = await statsResponse.json() as Array<{ course_id: string; enrolled: number }>;
  return Response.json({ likes: course.likes, enrolled: stats.find((x) => x.course_id === id)?.enrolled ?? 0 });
}
