"use client";
import { useState } from "react";
export function AdminCourseCreate() {
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(formData: FormData) {
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/admin/courses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: formData.get("id"), title: formData.get("title"), description: formData.get("description"), credits: Number(formData.get("credits")), level: formData.get("level"), isElective: formData.get("isElective") === "on" }) });
      const body = await response.json(); if (!response.ok) throw new Error(body.detail ?? `Ошибка ${response.status}`); window.location.reload();
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось создать курс"); } finally { setBusy(false); }
  }
  return <form action={submit} className="grid gap-3 rounded-xl border bg-white p-5 sm:grid-cols-2"><h2 className="font-bold sm:col-span-2">Добавить курс</h2>
    <label>ID<input name="id" pattern="[a-z0-9-]+" required className="mt-1 w-full rounded border p-2" /></label><label>Название<input name="title" minLength={2} required className="mt-1 w-full rounded border p-2" /></label>
    <label className="sm:col-span-2">Описание<textarea name="description" required className="mt-1 w-full rounded border p-2" /></label><label>Кредиты<input name="credits" type="number" min="1" required className="mt-1 w-full rounded border p-2" /></label><label>Уровень<select name="level" className="mt-1 w-full rounded border p-2"><option value="beginner">Начальный</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select></label><label className="flex items-center gap-2"><input name="isElective" type="checkbox" /> Факультатив</label>
    <button disabled={busy} className="rounded bg-red-600 px-4 py-2 text-white disabled:opacity-50">{busy ? "Создаём…" : "Создать курс"}</button>{error && <p role="alert" className="text-red-700 sm:col-span-2">{error}</p>}
  </form>;
}
