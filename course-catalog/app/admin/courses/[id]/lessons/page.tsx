import { redirect, notFound } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { API_URL } from "@/lib/api";
import { AdminLessons } from "@/components/AdminLessons";
type Lesson = { id: number; position: number; title: string; description?: string; durationSeconds: number; isPreview: boolean; hasVideo?: boolean; videoSize?: number | null };
export default async function AdminLessonPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const user = await verifySession(`/admin/courses/${encodeURIComponent(id)}/lessons`); if (user.role !== "admin") redirect("/courses");
  const token = await readToken();
  const response = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/lessons`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (response.status === 404) notFound(); if (!response.ok) throw new Error(`API ${response.status}`);
  const lessons = await response.json() as Lesson[];
  return <section className="mx-auto max-w-3xl space-y-5"><h1 className="text-3xl font-bold">Уроки курса</h1><AdminLessons courseId={id} initial={lessons} /></section>;
}
