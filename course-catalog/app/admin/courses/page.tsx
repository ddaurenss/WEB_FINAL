import { AccessDenied } from "@/components/AccessDenied";
import Link from "next/link";
import { verifySession } from "@/lib/dal";
import { API_URL } from "@/lib/api";
import { AdminCourseCreate } from "@/components/AdminCourseCreate";
import { AdminCourseEditor } from "@/components/AdminCourseEditor";

type Course = { id: string; title: string; description: string; credits: number; level: string; isElective: boolean };

export default async function AdminCoursesPage() {
  const user = await verifySession("/admin/courses");
  if (user.role !== "admin") return <AccessDenied />;
  const response = await fetch(`${API_URL}/courses?page=1&page_size=100&sort=title`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Не удалось загрузить курсы (${response.status}).`);
  const courses = await response.json() as Course[];
  return <main className="mx-auto max-w-4xl space-y-5">
    <header><p className="text-sm font-semibold uppercase tracking-wide text-red-700">Администрирование</p><h1 className="mt-1 text-3xl font-bold">Курсы и видеоуроки</h1><p className="mt-2 text-zinc-600">Создавайте, редактируйте и удаляйте курсы; управление уроками открывается отдельно.</p></header>
    <AdminCourseCreate />
    {courses.length ? <ul className="space-y-3">{courses.map((course) => <li key={course.id} className="space-y-3 rounded-xl border bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-bold">{course.title}</h2><p className="text-sm text-zinc-500">{course.id} · {course.level} · {course.credits} кредитов</p></div><Link className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-800 underline" href={`/admin/courses/${encodeURIComponent(course.id)}/lessons`}>Управлять уроками</Link></div>
      <AdminCourseEditor course={course} />
    </li>)}</ul> : <p className="rounded-xl border bg-white p-5 text-zinc-600">Пока нет курсов. Создайте первый курс выше.</p>}
  </main>;
}
