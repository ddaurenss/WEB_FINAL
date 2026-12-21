import Link from "next/link";
import { redirect } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { API_URL } from "@/lib/api";
import { FavoriteButton } from "@/components/FavoriteButton";
type Favorite = { id: string; title: string; description: string; credits: number; likes: number; level: string };
export default async function FavoritesPage() {
  const user = await verifySession("/favorites"); if (user.role !== "student") redirect("/courses");
  const token = await readToken(); const response = await fetch(`${API_URL}/favorites`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (!response.ok) throw new Error(`Не удалось загрузить избранное (${response.status})`);
  const courses = await response.json() as Favorite[];
  return <section className="mx-auto max-w-3xl space-y-5"><h1 className="text-3xl font-black">Избранное</h1>{courses.length ? <ul className="divide-y rounded-2xl border bg-white">{courses.map((course) => <li key={course.id} className="flex flex-wrap items-center justify-between gap-3 p-5"><div><Link href={`/courses/${encodeURIComponent(course.id)}`} className="font-bold text-red-700 underline">{course.title}</Link><p className="mt-1 text-sm text-zinc-600">{course.description}</p></div><FavoriteButton courseId={course.id} /></li>)}</ul> : <p className="rounded-xl border bg-white p-6 text-zinc-600">Вы ещё не добавили курсы в избранное.</p>}</section>;
}
