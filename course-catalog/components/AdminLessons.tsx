"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

type Lesson = { id: number; position: number; title: string; description?: string; durationSeconds: number; isPreview: boolean; hasVideo?: boolean; videoType?: string | null; videoSize?: number | null };
type ApiProblem = { detail?: string; title?: string };
const maximumBytes = Number(process.env.NEXT_PUBLIC_MAX_VIDEO_MB ?? "50") * 1024 * 1024;

async function messageFrom(response: Response) {
  const body = await response.json().catch(() => ({})) as ApiProblem;
  return body.detail ?? body.title ?? `Ошибка ${response.status}`;
}

export function AdminLessons({ courseId, initial }: { courseId: string; initial: Lesson[] }) {
  const [lessons, setLessons] = useState(initial);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState<number | null>(null);
  const router = useRouter();

  async function create(formData: FormData) {
    setBusy(true); setError(""); setNotice("");
    const position = String(formData.get("position") ?? "").trim();
    const payload = {
      ...(position ? { position: Number(position) } : {}),
      title: String(formData.get("title") ?? "").trim(),
      description: String(formData.get("description") ?? "").trim(),
      durationSeconds: Number(formData.get("durationSeconds")),
      isPreview: formData.get("isPreview") === "on",
    };
    try {
      const response = await fetch(`/api/admin/courses/${encodeURIComponent(courseId)}/lessons`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) throw new Error(await messageFrom(response));
      const created = await response.json() as Lesson;
      setLessons((current) => [...current, { ...created, ...payload, hasVideo: false }].sort((a, b) => a.position - b.position));
      setNotice("Урок создан. Теперь можно отдельно загрузить видео.");
      router.refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось создать урок"); }
    finally { setBusy(false); }
  }

  async function save(lessonId: number, formData: FormData) {
    setBusy(true); setError(""); setNotice("");
    const payload = {
      position: Number(formData.get("position")),
      title: String(formData.get("title") ?? "").trim(),
      description: String(formData.get("description") ?? "").trim(),
      durationSeconds: Number(formData.get("durationSeconds")),
      isPreview: formData.get("isPreview") === "on",
    };
    try {
      const response = await fetch(`/api/admin/lessons/${lessonId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) throw new Error(await messageFrom(response));
      setLessons((current) => current.map((item) => item.id === lessonId ? { ...item, ...payload } : item).sort((a, b) => a.position - b.position));
      setNotice("Изменения урока сохранены.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось сохранить урок"); }
    finally { setBusy(false); }
  }

  async function upload(lessonId: number, formData: FormData) {
    const file = formData.get("video");
    if (!(file instanceof File) || file.size === 0) { setError("Выберите MP4 или WebM файл."); return; }
    if (file.size > maximumBytes) { setError(`Видео превышает лимит ${Math.round(maximumBytes / (1024 * 1024))} МБ.`); return; }
    setUploading(lessonId); setError(""); setNotice("");
    try {
      const response = await fetch(`/api/lessons/${lessonId}/video-upload`, { method: "PUT", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file });
      if (!response.ok) throw new Error(await messageFrom(response));
      const result = await response.json() as { videoSize: number };
      setLessons((current) => current.map((item) => item.id === lessonId ? { ...item, hasVideo: true, videoType: file.type.endsWith("webm") ? "webm" : "mp4", videoSize: result.videoSize } : item));
      setNotice("Видео загружено. При ошибке файл можно выбрать и отправить повторно.");
      router.refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Загрузка не удалась. Выберите файл и попробуйте снова."); }
    finally { setUploading(null); }
  }

  async function remove(lesson: Lesson) {
    if (!window.confirm(`Удалить урок «${lesson.title}» вместе с видео?`)) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`/api/admin/lessons/${lesson.id}`, { method: "DELETE" });
      if (!response.ok) throw new Error(await messageFrom(response));
      setLessons((current) => current.filter((item) => item.id !== lesson.id));
      setNotice("Урок удалён.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось удалить урок"); }
    finally { setBusy(false); }
  }

  return <div className="space-y-5">
    <form action={create} className="grid gap-3 rounded-xl border bg-white p-5 sm:grid-cols-2">
      <h2 className="font-bold sm:col-span-2">Добавить урок</h2>
      <label>Позиция <span className="text-zinc-500">(необязательно)</span><input name="position" type="number" min="1" max="10000" placeholder={String(lessons.length + 1)} className="mt-1 w-full rounded border p-2" /></label>
      <label>Название<input name="title" minLength={3} maxLength={120} required className="mt-1 w-full rounded border p-2" /></label>
      <label className="sm:col-span-2">Описание<textarea name="description" maxLength={2000} className="mt-1 w-full rounded border p-2" /></label>
      <label>Длительность, секунд<input name="durationSeconds" type="number" min="1" max="21600" defaultValue="300" required className="mt-1 w-full rounded border p-2" /></label>
      <label className="flex items-center gap-2 self-end"><input type="checkbox" name="isPreview" /> Превью для вошедших гостей</label>
      <button type="submit" disabled={busy} className="rounded bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{busy ? "Сохраняем…" : "Создать урок"}</button>
    </form>
    {notice && <p role="status" className="text-sm text-green-800">{notice}</p>}
    {error && <p role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    {lessons.length ? <ol className="space-y-3">
      {lessons.map((lesson) => <li key={lesson.id} className="rounded-xl border bg-white p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h3 className="font-bold">{lesson.position}. {lesson.title}</h3><span className="text-sm text-zinc-500">{lesson.hasVideo ? `Видео ${lesson.videoType?.toUpperCase() ?? "готово"} · ${Math.max(1, Math.round((lesson.videoSize ?? 0) / 1024))} КБ` : "Черновик · видео не загружено"}{lesson.isPreview && " · превью"}</span></div>
        <form action={(formData) => save(lesson.id, formData)} className="grid gap-3 sm:grid-cols-2">
          <label>Позиция<input name="position" type="number" min="1" max="10000" defaultValue={lesson.position} required className="mt-1 w-full rounded border p-2" /></label>
          <label>Название<input name="title" minLength={3} maxLength={120} defaultValue={lesson.title} required className="mt-1 w-full rounded border p-2" /></label>
          <label className="sm:col-span-2">Описание<textarea name="description" maxLength={2000} defaultValue={lesson.description ?? ""} className="mt-1 w-full rounded border p-2" /></label>
          <label>Длительность, секунд<input name="durationSeconds" type="number" min="1" max="21600" defaultValue={lesson.durationSeconds} required className="mt-1 w-full rounded border p-2" /></label>
          <label className="flex items-center gap-2 self-end"><input type="checkbox" name="isPreview" defaultChecked={lesson.isPreview} /> Превью</label>
          <button type="submit" disabled={busy || uploading !== null} className="rounded border px-4 py-2 font-semibold disabled:opacity-50">Сохранить урок</button>
          <button type="button" onClick={() => void remove(lesson)} disabled={busy || uploading !== null} className="rounded border border-red-300 px-4 py-2 font-semibold text-red-800 disabled:opacity-50">Удалить урок</button>
        </form>
        <form action={(formData) => upload(lesson.id, formData)} className="mt-4 flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-end">
          <label className="flex-1 text-sm font-semibold">{lesson.hasVideo ? "Заменить видео" : "Загрузить видео"} · до {Math.round(maximumBytes / (1024 * 1024))} МБ<input name="video" type="file" accept="video/mp4,video/webm,.mp4,.webm" required className="mt-1 block w-full text-sm" /></label>
          <button type="submit" disabled={busy || uploading !== null} className="rounded bg-zinc-800 px-4 py-2 font-semibold text-white disabled:opacity-50">{uploading === lesson.id ? "Загружаем…" : "Отправить видео"}</button>
        </form>
        {lesson.hasVideo && <video controls preload="metadata" playsInline aria-label={`Предпросмотр урока: ${lesson.title}`} className="mt-4 aspect-video w-full max-w-xl rounded-lg bg-black" src={`/api/lessons/${lesson.id}/video`} />}
      </li>)}
    </ol> : <p className="rounded-xl border bg-white p-5 text-zinc-600">Уроков пока нет. Создайте первый урок выше.</p>}
  </div>;
}
