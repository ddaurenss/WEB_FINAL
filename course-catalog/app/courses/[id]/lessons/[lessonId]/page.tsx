import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { ProgressToggle } from "./progress-toggle";
type Lesson = { id: number; courseId: string; position: number; title: string; description: string; durationSeconds: number; isPreview: boolean };
export default async function LessonPage({ params }: { params: Promise<{ id: string; lessonId: string }> }) {
  const { id, lessonId } = await params;
  const token = await readToken();
  if (!token) redirect("/login?next=" + encodeURIComponent(`/courses/${id}/lessons/${lessonId}`));
  const response = await fetch(`${API_URL}/lessons/${encodeURIComponent(lessonId)}`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (response.status === 404) notFound();
  if (response.status === 403) return <section className="mx-auto max-w-3xl rounded-xl border bg-white p-8"><h1 className="text-2xl font-bold">Нужна запись на курс</h1><p className="mt-3 text-zinc-600">Запишитесь на курс, чтобы смотреть этот урок.</p><Link className="mt-5 inline-block text-red-700 underline" href={`/courses/${id}`}>Вернуться к курсу</Link></section>;
  if (!response.ok) throw new Error(`Не удалось загрузить урок (${response.status})`);
  const lesson = await response.json() as Lesson;
  return <article className="mx-auto max-w-4xl space-y-5">
    <Link className="text-sm text-red-700 underline" href={`/courses/${id}`}>← К курсу</Link>
    <h1 className="text-3xl font-bold">{lesson.title}</h1>
    <p className="text-zinc-600">{lesson.description}</p>
    <video controls preload="metadata" className="w-full rounded-xl bg-black" src={`/api/lessons/${lessonId}/video`} />
    <ProgressToggle lessonId={Number(lessonId)} />
  </article>;
}
