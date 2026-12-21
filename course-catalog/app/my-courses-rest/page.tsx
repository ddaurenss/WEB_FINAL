import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { API_URL } from "@/lib/api";
type Enrollment = { id: number; courseId: string; courseTitle: string };
export default async function MyCoursesRestPage() {
  const user = await verifySession("/my-courses-rest");
  if (user.student_id === null) return <p>Для учётной записи администратора нет личных курсов.</p>;
  const token = await readToken();
  const response = await fetch(`${API_URL}/students/${user.student_id}/enrollments`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (!response.ok) throw new Error(`Не удалось загрузить записи (${response.status})`);
  const enrollments = await response.json() as Enrollment[];
  return <main className="mx-auto max-w-2xl p-6"><h1 className="text-2xl font-bold">Мои курсы</h1>
    {enrollments.length ? <ul className="mt-4 list-disc pl-6">{enrollments.map((e) => <li key={e.id}>{e.courseTitle}</li>)}</ul> : <p className="mt-4 text-zinc-600">Вы пока не записаны на курсы.</p>}
  </main>;
}
