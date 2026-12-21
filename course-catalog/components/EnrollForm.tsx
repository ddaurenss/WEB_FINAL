"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
type Status = "idle" | "sending" | "done" | "rejected" | "error";
export function EnrollForm({ courseId }: { courseId: string }) {
  const [status, setStatus] = useState<Status>("idle");
  const [message, setMessage] = useState("");
  const router = useRouter();
  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setStatus("sending"); setMessage("");
    try {
      const res = await fetch("/api/enrollments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ courseId }) });
      if (res.status === 401) { router.push(`/login?next=${encodeURIComponent(`/courses/${courseId}`)}`); return; }
      if (!res.ok) { const body = await res.json().catch(() => ({})); setMessage(body.detail ?? `Ошибка: ${res.status}`); setStatus("rejected"); return; }
      const enrollment = await res.json(); setMessage(`Номер записи: ${enrollment.id}`); setStatus("done");
    } catch { setStatus("error"); }
  }
  return <form onSubmit={handleSubmit} className="flex max-w-sm flex-col gap-3">
    <p className="text-sm text-zinc-600">Запись доступна вошедшим студентам.</p>
    <button type="submit" disabled={status === "sending" || status === "done"} className="rounded-md bg-red-600 px-4 py-2 text-white disabled:opacity-50">{status === "sending" ? "Отправляем…" : status === "done" ? "Вы записаны" : "Записаться"}</button>
    <div aria-live="polite">{status === "done" && <p>{message}</p>}{status === "rejected" && <p role="alert" className="text-red-600">{message}</p>}{status === "error" && <p role="alert" className="text-red-600">Не удалось записаться</p>}</div>
  </form>;
}
