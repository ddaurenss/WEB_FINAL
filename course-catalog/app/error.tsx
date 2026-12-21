"use client";

export default function AppError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <section role="alert" className="mx-auto max-w-2xl rounded-xl border border-red-200 bg-white p-6">
    <h1 className="text-2xl font-bold">Не удалось загрузить страницу</h1>
    <p className="mt-2 text-zinc-600">Сервис временно недоступен. Попробуйте ещё раз.</p>
    <button type="button" onClick={reset} className="mt-4 rounded bg-red-600 px-4 py-2 font-semibold text-white">Повторить</button>
  </section>;
}
