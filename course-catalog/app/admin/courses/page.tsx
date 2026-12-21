import Link from "next/link";
import { redirect } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { API_URL } from "@/lib/api";
import { AdminCourseCreate } from "@/components/AdminCourseCreate";
type Course = { id: string; title: string };
export default async function AdminCoursesPage() {
  const user = await verifySession(); if (user.role !== "admin") redirect("/courses");
  const response = await fetch(`${API_URL}/courses`, { cache: "no-store" }); const courses = response.ok ? await response.json() as Course[] : [];
  return <section className="mx-auto max-w-3xl space-y-5"><h1 className="text-3xl font-bold">Управление курсами и уроками</h1><AdminCourseCreate /><ul className="divide-y rounded-xl border bg-white">{courses.map((course) => <li key={course.id} className="flex items-center justify-between gap-3 p-4"><span>{course.title}</span><Link className="text-red-700 underline" href={`/admin/courses/${encodeURIComponent(course.id)}/lessons`}>Уроки</Link></li>)}</ul></section>;
}
