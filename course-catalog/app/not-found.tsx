import Link from "next/link";

export default function NotFound() {
  return <main className="mx-auto max-w-3xl px-4 py-20 text-center">
    <p className="text-sm font-semibold text-blue-700">404</p>
    <h1 className="mt-3 text-3xl font-bold">Страница не найдена</h1>
    <p className="mt-3 text-slate-600">Проверьте адрес или вернитесь к каталогу курсов.</p>
    <Link className="mt-6 inline-flex rounded-lg bg-blue-700 px-4 py-2 font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2" href="/courses">Открыть каталог</Link>
  </main>;
}
