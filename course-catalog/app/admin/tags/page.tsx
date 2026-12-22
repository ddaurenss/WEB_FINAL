import { AccessDenied } from "@/components/AccessDenied";
import { verifySession } from "@/lib/dal";
import { AdminTagManager } from "@/components/AdminTagManager";

export default async function AdminTagsPage() {
  const user = await verifySession("/admin/tags");
  if (user.role !== "admin") return <AccessDenied />;
  return <main className="mx-auto max-w-4xl space-y-5"><header><p className="text-sm font-bold uppercase tracking-widest text-red-700">Администрирование</p><h1 className="mt-1 text-3xl font-black">Темы курсов</h1><p className="mt-2 text-zinc-600">Добавляйте и удаляйте метки, которые используются в каталоге.</p></header><AdminTagManager /></main>;
}
