import { verifySession } from "@/lib/dal";
import { logout } from "./actions";

export default async function AccountPage() {
  const user = await verifySession();
  return <section className="mx-auto max-w-xl rounded-xl border bg-white p-8 shadow-sm">
    <h1 className="mb-6 text-2xl font-bold">Account</h1>
    <dl className="space-y-3"><div><dt className="text-sm text-zinc-500">E-mail</dt><dd>{user.email}</dd></div>
      <div><dt className="text-sm text-zinc-500">Role</dt><dd>{user.role}</dd></div>
      {user.student_id !== null && <div><dt className="text-sm text-zinc-500">Student profile</dt><dd>{user.student_id}</dd></div>}
    </dl>
    <form action={logout} className="mt-8"><button className="rounded-md bg-zinc-900 px-4 py-2 text-white">Log out</button></form>
  </section>;
}
