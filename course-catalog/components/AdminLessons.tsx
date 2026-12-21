"use client";
import { useState } from "react";
type Lesson = { id: number; position: number; title: string; description?: string; durationSeconds: number; isPreview: boolean; hasVideo?: boolean; videoSize?: number | null };
export function AdminLessons({ courseId, initial }: { courseId: string; initial: Lesson[] }) {
  const [lessons, setLessons] = useState(initial); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function create(formData: FormData) {
    setBusy(true); setError("");
    try {
      const response = await fetch(`/api/admin/courses/${encodeURIComponent(courseId)}/lessons`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ position: Number(formData.get("position")), title: formData.get("title"), description: formData.get("description"), durationSeconds: Number(formData.get("durationSeconds")), isPreview: formData.get("isPreview") === "on" }) });
      const body = await response.json(); if (!response.ok) throw new Error(body.detail ?? `Ошибка ${response.status}`);
      const file = formData.get("video");
      if (file instanceof File && file.size) {
        const upload = await fetch(`/api/lessons/${body.id}/video-upload`, { method: "PUT", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file });
        if (!upload.ok) throw new Error(`Урок создан как черновик, но видео не загружено (${upload.status})`);
      }
      setLessons([...lessons, { ...body, durationSeconds: Number(formData.get("durationSeconds")), isPreview: formData.get("isPreview") === "on", hasVideo: file instanceof File && file.size > 0 }].sort((a,b) => a.position-b.position));
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось сохранить урок"); }
    finally { setBusy(false); }
  }
  async function remove(id: number) { if (!window.confirm("Удалить этот урок?")) return; const r = await fetch(`/api/admin/lessons/${id}`, { method: "DELETE" }); if (r.ok) setLessons(lessons.filter((x) => x.id !== id)); else setError(`Не удалось удалить урок (${r.status})`); }
  return <div className="space-y-6"><form action={create} className="grid gap-3 rounded-xl border bg-white p-5 sm:grid-cols-2">
    <label>Порядок<input name="position" type="number" min="1" required defaultValue={lessons.length+1} className="mt-1 w-full rounded border p-2" /></label>
    <label>Название<input name="title" minLength={2} required className="mt-1 w-full rounded border p-2" /></label>
    <label className="sm:col-span-2">Описание<textarea name="description" maxLength={5000} className="mt-1 w-full rounded border p-2" /></label>
    <label>Длительность, секунд<input name="durationSeconds" type="number" min="0" defaultValue="0" className="mt-1 w-full rounded border p-2" /></label>
    <label className="flex items-center gap-2"><input type="checkbox" name="isPreview" /> Превью</label>
    <label className="sm:col-span-2">Видео (MP4/WebM, до {process.env.NEXT_PUBLIC_MAX_VIDEO_MB ?? "50"} МБ)<input name="video" type="file" accept="video/mp4,video/webm" className="mt-1 block w-full" /></label>
    <button disabled={busy} className="rounded bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{busy ? "Сохраняем…" : "Создать урок"}</button>
  </form>{error && <p role="alert" className="text-red-700">{error}</p>}
    <ul className="divide-y rounded-xl border bg-white">{lessons.map((lesson) => <li key={lesson.id} className="flex flex-wrap items-center justify-between gap-3 p-4"><span>{lesson.position}. {lesson.title} · {lesson.hasVideo ? "Видео загружено" : "Черновик без видео"}{lesson.isPreview ? " · превью" : ""}</span><button onClick={() => void remove(lesson.id)} className="text-red-700 underline">Удалить</button></li>)}</ul>
  </div>;
}
