import { AccessDenied } from "@/components/AccessDenied";
import { notFound } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { API_URL } from "@/lib/api";
import { AdminLessons } from "@/components/AdminLessons";
import { AdminCourseTags } from "@/components/AdminCourseTags";
type Lesson = { id: number; position: number; title: string; description?: string; durationSeconds: number; isPreview: boolean; hasVideo?: boolean; videoSize?: number | null };
type Course = { id: string; title: string; tags: string[] };
export default async function AdminLessonPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const user = await verifySession(`/admin/courses/${encodeURIComponent(id)}/lessons`); if (user.role !== "admin") return <AccessDenied />;
  const token = await readToken();
  const [response, courseResponse] = await Promise.all([
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}/lessons`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" }),
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" }),
  ]);
  if (response.status === 404 || courseResponse.status === 404) notFound(); if (!response.ok || !courseResponse.ok) throw new Error("Не удалось загрузить курс и уроки.");
  const lessons = await response.json() as Lesson[];
  const course = await courseResponse.json() as Course;
  return <section className="mx-auto max-w-3xl space-y-5"><header><h1 className="text-3xl font-bold">{course.title}</h1><p className="mt-1 text-sm text-zinc-500">Уроки и метки каталога</p></header><AdminCourseTags courseId={id} initial={course.tags ?? []} /><AdminLessons courseId={id} initial={lessons} /></section>;
}
