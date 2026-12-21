"use client";

export default function AdminCoursesError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <section role="alert" className="mx-auto max-w-3xl rounded-xl border border-red-200 bg-white p-6">
    <h1 className="text-xl font-bold">Не удалось загрузить редактор курсов</h1>
    <p className="mt-2 text-zinc-600">Попробуйте обновить страницу после проверки соединения с API.</p>
    <button type="button" onClick={reset} className="mt-4 rounded bg-red-600 px-4 py-2 font-semibold text-white">Повторить</button>
  </section>;
}
