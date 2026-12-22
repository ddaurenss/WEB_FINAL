import { AccessDenied } from "@/components/AccessDenied";
import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { verifySession } from "@/lib/dal";

type Analytics = {
  students: number;
  courses: number;
  enrollments: number;
  completedCourses: number;
  averageProgress: number;
  coursesByEnrollment: Array<{ courseId: string; title: string; enrollments: number; completedStudents: number; averageRating: number }>;
};

export default async function AdminAnalyticsPage() {
  const user = await verifySession("/admin/analytics");
  if (user.role !== "admin") return <AccessDenied />;
  const token = await (await import("@/lib/session")).readToken();
  const response = await fetch(`${API_URL}/admin/analytics`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" });
  if (response.status === 401) redirect("/login?expired=1&next=%2Fadmin%2Fanalytics");
  if (!response.ok) throw new Error("Не удалось загрузить аналитику курсов.");
  const data = await response.json() as Analytics;
  const metrics = [
    ["Студенты", data.students], ["Курсы", data.courses], ["Записи", data.enrollments],
    ["Завершённые курсы", data.completedCourses], ["Средний прогресс", `${data.averageProgress}%`],
  ];
  return <main className="mx-auto max-w-5xl space-y-6"><header><p className="text-sm font-bold uppercase tracking-widest text-red-700">Администрирование</p><h1 className="mt-1 text-3xl font-black">Аналитика обучения</h1><p className="mt-2 text-zinc-600">Записи, завершение курсов и оценки по каталогу.</p></header><section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">{metrics.map(([label, value]) => <article key={label} className="rounded-xl border bg-white p-4"><p className="text-sm text-zinc-500">{label}</p><p className="mt-1 text-3xl font-black text-red-700">{value}</p></article>)}</section><section className="overflow-hidden rounded-xl border bg-white"><h2 className="px-4 py-3 text-lg font-bold">Курсы</h2><div className="overflow-x-auto"><table className="w-full min-w-[620px] border-collapse text-left text-sm"><thead className="bg-zinc-50 text-zinc-600"><tr><th className="px-4 py-3">Курс</th><th className="px-4 py-3">Записи</th><th className="px-4 py-3">Завершили</th><th className="px-4 py-3">Оценка</th></tr></thead><tbody>{data.coursesByEnrollment.map((item) => <tr key={item.courseId} className="border-t"><td className="px-4 py-3"><span className="font-semibold">{item.title}</span><code className="ml-2 text-xs text-zinc-500">{item.courseId}</code></td><td className="px-4 py-3">{item.enrollments}</td><td className="px-4 py-3">{item.completedStudents}</td><td className="px-4 py-3">★ {item.averageRating.toFixed(1)}</td></tr>)}</tbody></table></div></section></main>;
}
