"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

export function EnrollForm({ courseId, enrollmentId = null }: { courseId: string; enrollmentId?: number | null }) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const router = useRouter();
  const enrolled = enrollmentId !== null;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true); setMessage(""); setError("");
    try {
      const response = enrolled
        ? await fetch(`/api/enrollments/${enrollmentId}`, { method: "DELETE" })
        : await fetch("/api/enrollments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ courseId }) });
      if (response.status === 401) { router.push(`/login?next=${encodeURIComponent(`/courses/${courseId}`)}`); return; }
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string; title?: string };
        setError(body.detail ?? body.title ?? `Ошибка: ${response.status}`);
        return;
      }
      setMessage(enrolled ? "Запись отменена." : "Вы записаны. Прогресс будет сохраняться по мере просмотра уроков.");
      router.refresh();
    } catch {
      setError("Сервис временно недоступен. Попробуйте ещё раз.");
    } finally {
      setPending(false);
    }
  }

  return <form onSubmit={handleSubmit} className="mt-3 flex max-w-md flex-col gap-3">
    <p className="text-sm text-zinc-600">{enrolled ? "Курс добавлен в ваш учебный план." : "Запись доступна зарегистрированным студентам."}</p>
    <button type="submit" disabled={pending} className={`rounded-lg px-4 py-2 font-semibold text-white disabled:opacity-50 ${enrolled ? "bg-zinc-700 hover:bg-zinc-800" : "bg-red-600 hover:bg-red-700"}`}>
      {pending ? "Сохраняем…" : enrolled ? "Отменить запись" : "Записаться на курс"}
    </button>
    {message && <p role="status" aria-live="polite" className="text-sm text-green-800">{message}</p>}
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
  </form>;
}
