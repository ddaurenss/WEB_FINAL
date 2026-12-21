"use client";

export default function CoursesError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <section className="space-y-4 rounded-xl border bg-white p-6">
    <h1 className="text-2xl font-bold">Каталог временно недоступен</h1>
    <p>Проверьте соединение с сервисом и повторите попытку.</p>
    <button type="button" onClick={reset} className="rounded-md border px-4 py-2">Повторить</button>
  </section>;
}
