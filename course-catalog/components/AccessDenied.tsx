import Link from "next/link";

export function AccessDenied() {
  return <section className="mx-auto max-w-2xl space-y-3 rounded-xl border p-6" role="alert">
    <h1 className="text-2xl font-bold">Недостаточно прав</h1>
    <p>Эта страница доступна администратору.</p>
    <Link href="/courses" className="font-semibold underline">Вернуться в каталог</Link>
  </section>;
}
