import { redirect } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { AdminReviewModeration } from "@/components/AdminReviewModeration";

export default async function AdminReviewsPage() {
  const user = await verifySession("/admin/reviews");
  if (user.role !== "admin") redirect("/courses");
  return <main className="mx-auto max-w-4xl space-y-5"><header><p className="text-sm font-bold uppercase tracking-widest text-red-700">Администрирование</p><h1 className="mt-1 text-3xl font-black">Отзывы</h1><p className="mt-2 text-zinc-600">Проверяйте отзывы студентов и скрывайте неподходящие публикации.</p></header><AdminReviewModeration /></main>;
}
