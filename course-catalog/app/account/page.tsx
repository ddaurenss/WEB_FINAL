import { verifySession } from "@/lib/dal";
import { logout } from "./actions";
import Link from "next/link";

export default async function AccountPage() {
  const user = await verifySession("/account");
  return <section className="mx-auto max-w-xl rounded-xl border bg-white p-8 shadow-sm">
    <h1 className="mb-6 text-2xl font-bold">Account</h1>
    <dl className="space-y-3"><div><dt className="text-sm text-zinc-500">E-mail</dt><dd>{user.email}</dd></div>
      <div><dt className="text-sm text-zinc-500">Role</dt><dd>{user.role}</dd></div>
      {user.student_id !== null && <div><dt className="text-sm text-zinc-500">Student profile</dt><dd>{user.student_id}</dd></div>}
    </dl>
    <div className="mt-6 flex flex-wrap gap-3"><Link href={user.role === "admin" ? "/admin/courses" : "/my-courses"} className="rounded-md border border-red-200 px-4 py-2 font-semibold text-red-800">{user.role === "admin" ? "Управление каталогом" : "Мои курсы"}</Link>{user.role === "admin" && <><Link href="/admin/analytics" className="rounded-md border px-4 py-2 font-semibold">Аналитика</Link><Link href="/admin/reviews" className="rounded-md border px-4 py-2 font-semibold">Отзывы</Link><Link href="/admin/tags" className="rounded-md border px-4 py-2 font-semibold">Темы</Link><Link href="/admin/certificates" className="rounded-md border px-4 py-2 font-semibold">Сертификаты</Link></>}<form action={logout}><button className="rounded-md bg-zinc-900 px-4 py-2 text-white">Выйти</button></form></div>
  </section>;
}
