"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FieldMessage } from "@/components/FieldMessage";
import { fieldAccessibility, readFormProblem, type FormErrors } from "@/lib/form-problem";

type Lesson = {
  id: number;
  position: number;
  title: string;
  description?: string;
  durationSeconds: number;
  isPreview: boolean;
  hasVideo?: boolean;
  videoType?: string | null;
  videoSize?: number | null;
  videoStatus?: "draft" | "processing" | "ready" | "failed";
  videoCodec?: string | null;
  hasPoster?: boolean;
};
type ApiProblem = { detail?: string; title?: string };
type Transcript = { lessonId: number; chunks: number; vtt: string };
const maximumBytes = Number(process.env.NEXT_PUBLIC_MAX_VIDEO_MB ?? "50") * 1024 * 1024;

async function messageFrom(response: Response) {
  const body = await response.json().catch(() => ({})) as ApiProblem;
  return body.detail ?? body.title ?? `Ошибка ${response.status}`;
}

function videoStatus(lesson: Lesson) {
  if (lesson.videoStatus === "processing") return "Обрабатывается: проверяем ролик и создаём постер…";
  if (lesson.videoStatus === "failed") return "Ошибка обработки · загрузите видео повторно";
  if (lesson.hasVideo) return `Видео ${lesson.videoType?.toUpperCase() ?? "готово"}${lesson.videoCodec ? ` · ${lesson.videoCodec}` : ""} · ${Math.max(1, Math.round((lesson.videoSize ?? 0) / 1024))} КБ`;
  return "Черновик · видео не загружено";
}

function durationFrom(form: FormData): number {
  return Number(form.get("durationMinutes") ?? 0) * 60 + Number(form.get("durationRemainder") ?? 0);
}

function DurationFields({ seconds = 300, fields, prefix }: { seconds?: number; fields: FormErrors; prefix: string }) {
  return <fieldset className="grid grid-cols-2 gap-2">
    <legend className="text-sm font-medium">Длительность</legend>
    <label>Минуты<input name="durationMinutes" type="number" min="0" max="360" defaultValue={Math.floor(seconds / 60)} required {...fieldAccessibility("durationSeconds", fields, prefix)} className="mt-1 w-full rounded border p-2" /><FieldMessage name="durationSeconds" fields={fields} prefix={prefix} /></label>
    <label>Секунды<input name="durationRemainder" type="number" min="0" max="59" defaultValue={seconds % 60} required className="mt-1 w-full rounded border p-2" /></label>
  </fieldset>;
}

function sendVideo(lessonId: number, file: File, onProgress: (percent: number) => void): Promise<Response> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("PUT", `/api/lessons/${lessonId}/video-upload`);
    request.setRequestHeader("Content-Type", file.type || "application/octet-stream");
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round(event.loaded / event.total * 100));
    };
    request.onerror = () => reject(new Error("Не удалось соединиться с сервером."));
    request.onabort = () => reject(new Error("Загрузка отменена."));
    request.onload = () => {
      if (!request.status) { reject(new Error("Сервер недоступен.")); return; }
      resolve(new Response(request.responseText, {
        status: request.status,
        headers: { "Content-Type": request.getResponseHeader("Content-Type") || "application/json" },
      }));
    };
    request.send(file);
  });
}

export function AdminLessons({ courseId, initial }: { courseId: string; initial: Lesson[] }) {
  const [lessons, setLessons] = useState(initial);
  const [error, setError] = useState("");
  const [formFields, setFormFields] = useState<Record<string, FormErrors>>({});
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploadErrors, setUploadErrors] = useState<Record<number, string>>({});
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploading, setUploading] = useState<number | null>(null);
  const [transcriptOpen, setTranscriptOpen] = useState<number[]>([]);
  const [transcripts, setTranscripts] = useState<Record<number, string>>({});
  const [transcriptBusy, setTranscriptBusy] = useState<number | null>(null);
  const router = useRouter();

  async function handleFormError(response: Response, prefix: string) {
    const problem = await readFormProblem(response);
    if (problem.fields.durationSeconds) problem.fields.durationSeconds = "Проверьте длительность урока";
    if (response.status === 409) problem.fields.position = "Эта позиция уже занята";
    setFormFields((current) => ({ ...current, [prefix]: problem.fields }));
    if (!Object.keys(problem.fields).length) setError(problem.message);
  }

  async function create(formData: FormData, form: HTMLFormElement) {
    setBusy(true); setError(""); setNotice("");
    setFormFields((current) => ({ ...current, create: {} }));
    const position = String(formData.get("position") ?? "").trim();
    const payload = {
      ...(position ? { position: Number(position) } : {}),
      title: String(formData.get("title") ?? "").trim(),
      description: String(formData.get("description") ?? "").trim(),
      durationSeconds: durationFrom(formData),
      isPreview: formData.get("isPreview") === "on",
    };
    if (payload.durationSeconds < 1 || payload.durationSeconds > 21600) { setFormFields((current) => ({ ...current, create: { durationSeconds: "Укажите длительность от 1 секунды до 6 часов." } })); setBusy(false); return; }
    try {
      const response = await fetch(`/api/admin/courses/${encodeURIComponent(courseId)}/lessons`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) { await handleFormError(response, "create"); return; }
      const created = await response.json() as Lesson;
      const createdLesson: Lesson = { ...created, ...payload, hasVideo: false, videoStatus: "draft" };
      setLessons((current) => [...current, createdLesson].sort((a, b) => a.position - b.position));
      setNotice("Урок создан. Загрузите видео, чтобы опубликовать его в каталоге.");
      form.reset();
      router.refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось создать урок"); }
    finally { setBusy(false); }
  }

  async function save(lessonId: number, formData: FormData) {
    setBusy(true); setError(""); setNotice("");
    const prefix = `lesson-${lessonId}`;
    setFormFields((current) => ({ ...current, [prefix]: {} }));
    const payload = {
      position: Number(formData.get("position")),
      title: String(formData.get("title") ?? "").trim(),
      description: String(formData.get("description") ?? "").trim(),
      durationSeconds: durationFrom(formData),
      isPreview: formData.get("isPreview") === "on",
    };
    if (payload.durationSeconds < 1 || payload.durationSeconds > 21600) { setFormFields((current) => ({ ...current, [prefix]: { durationSeconds: "Укажите длительность от 1 секунды до 6 часов." } })); setBusy(false); return; }
    try {
      const response = await fetch(`/api/admin/lessons/${lessonId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) { await handleFormError(response, prefix); return; }
      setLessons((current) => current.map((item) => item.id === lessonId ? { ...item, ...payload } : item).sort((a, b) => a.position - b.position));
      setNotice("Изменения урока сохранены.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось сохранить урок"); }
    finally { setBusy(false); }
  }

  function submitCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    void create(new FormData(form), form);
  }

  function submitLesson(event: FormEvent<HTMLFormElement>, lessonId: number) {
    event.preventDefault();
    void save(lessonId, new FormData(event.currentTarget));
  }

  async function upload(lessonId: number, formData: FormData) {
    const file = formData.get("video");
    const fieldError = (message: string) => setUploadErrors((current) => ({ ...current, [lessonId]: message }));
    fieldError("");
    if (!(file instanceof File) || file.size === 0) { fieldError("Выберите MP4 или WebM файл."); return; }
    if (file.size > maximumBytes) { fieldError(`Видео превышает лимит ${Math.round(maximumBytes / (1024 * 1024))} МБ.`); return; }
    setUploading(lessonId); setUploadProgress(0); setError(""); setNotice("");
    try {
      const response = await sendVideo(lessonId, file, setUploadProgress);
      if (!response.ok) throw new Error(await messageFrom(response));
      const result = await response.json() as { videoSize: number; videoStatus?: string };
      setLessons((current) => current.map((item) => item.id === lessonId ? { ...item, hasVideo: false, videoStatus: "processing", videoSize: result.videoSize, videoType: file.type.endsWith("webm") ? "webm" : "mp4" } : item));
      setNotice("Видео загружено. Проверяю готовность ролика и постера…");

      let finalStatus: Lesson["videoStatus"] = "processing";
      for (let attempt = 0; attempt < 60; attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        const statusResponse = await fetch(`/api/admin/lessons/${lessonId}`, { cache: "no-store" });
        if (!statusResponse.ok) throw new Error(await messageFrom(statusResponse));
        const updated = await statusResponse.json() as Lesson;
        finalStatus = updated.videoStatus ?? (updated.hasVideo ? "ready" : "failed");
        setLessons((current) => current.map((item) => item.id === lessonId ? { ...item, ...updated } : item));
        if (finalStatus !== "processing") break;
      }
      if (finalStatus === "ready") {
        setNotice("Видео обработано: оно доступно в уроке, а постер создан.");
        router.refresh();
      } else if (finalStatus === "failed") {
        setError("Видео не удалось обработать. Проверьте файл и загрузите его повторно.");
      } else {
        setNotice("Обработка всё ещё идёт. Обновите страницу через минуту, чтобы увидеть результат.");
      }
    } catch (cause) { fieldError(cause instanceof Error ? cause.message : "Загрузка не удалась. Выберите файл и попробуйте снова."); }
    finally { setUploading(null); }
  }

  async function toggleTranscript(lessonId: number) {
    if (transcriptOpen.includes(lessonId)) {
      setTranscriptOpen((current) => current.filter((id) => id !== lessonId));
      return;
    }
    setTranscriptOpen((current) => [...current, lessonId]);
    if (transcripts[lessonId] !== undefined) return;
    setTranscriptBusy(lessonId); setError("");
    try {
      const response = await fetch(`/api/admin/lessons/${lessonId}/transcript`, { cache: "no-store" });
      if (!response.ok) throw new Error(await messageFrom(response));
      const result = await response.json() as Transcript;
      setTranscripts((current) => ({ ...current, [lessonId]: result.vtt }));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось загрузить расшифровку"); }
    finally { setTranscriptBusy(null); }
  }

  async function saveTranscript(lessonId: number) {
    setTranscriptBusy(lessonId); setError(""); setNotice("");
    try {
      const response = await fetch(`/api/admin/lessons/${lessonId}/transcript`, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ vtt: transcripts[lessonId] ?? "" }),
      });
      if (!response.ok) throw new Error(await messageFrom(response));
      const result = await response.json() as { chunks: number };
      setNotice(`Расшифровка сохранена: ${result.chunks} фрагм. Помощник урока теперь может отвечать с таймкодами.`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось сохранить расшифровку"); }
    finally { setTranscriptBusy(null); }
  }

  async function removeTranscript(lessonId: number) {
    if (!window.confirm("Удалить расшифровку? Помощник больше не сможет отвечать по тексту урока.")) return;
    setTranscriptBusy(lessonId); setError("");
    try {
      const response = await fetch(`/api/admin/lessons/${lessonId}/transcript`, { method: "DELETE" });
      if (!response.ok) throw new Error(await messageFrom(response));
      setTranscripts((current) => ({ ...current, [lessonId]: "" }));
      setNotice("Расшифровка удалена.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось удалить расшифровку"); }
    finally { setTranscriptBusy(null); }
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
    <form onSubmit={submitCreate} className="grid gap-3 rounded-xl border bg-white p-5 sm:grid-cols-2">
      <h2 className="font-bold sm:col-span-2">Добавить урок</h2>
      <label>Позиция <span className="text-zinc-500">(необязательно)</span><input name="position" {...fieldAccessibility("position", formFields.create ?? {}, "create-lesson")} type="number" min="1" max="10000" placeholder={String(lessons.length + 1)} className="mt-1 w-full rounded border p-2" /><FieldMessage name="position" fields={formFields.create ?? {}} prefix="create-lesson" /></label>
      <label>Название<input name="title" {...fieldAccessibility("title", formFields.create ?? {}, "create-lesson")} minLength={3} maxLength={120} required className="mt-1 w-full rounded border p-2" /><FieldMessage name="title" fields={formFields.create ?? {}} prefix="create-lesson" /></label>
      <label className="sm:col-span-2">Описание<textarea name="description" {...fieldAccessibility("description", formFields.create ?? {}, "create-lesson")} maxLength={2000} className="mt-1 w-full rounded border p-2" /><FieldMessage name="description" fields={formFields.create ?? {}} prefix="create-lesson" /></label>
      <DurationFields fields={formFields.create ?? {}} prefix="create-lesson" />
      <label className="flex items-center gap-2 self-end"><input type="checkbox" name="isPreview" /> Превью для вошедших гостей</label>
      <button type="submit" disabled={busy || uploading !== null} className="rounded bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{busy ? "Сохраняем…" : "Создать урок"}</button>
    </form>
    {notice && <p role="status" className="text-sm text-green-800">{notice}</p>}
    {error && <p role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    {lessons.length ? <ol className="space-y-3">
      {lessons.map((lesson) => <li key={lesson.id} className="rounded-xl border bg-white p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h3 className="font-bold">{lesson.position}. {lesson.title}</h3><span className={`text-sm ${lesson.videoStatus === "failed" ? "text-red-700" : "text-zinc-500"}`}>{videoStatus(lesson)}{lesson.isPreview && " · превью"}</span></div>
        <form onSubmit={(event) => submitLesson(event, lesson.id)} className="grid gap-3 sm:grid-cols-2">
          <label>Позиция<input name="position" {...fieldAccessibility("position", formFields[`lesson-${lesson.id}`] ?? {}, `lesson-${lesson.id}`)} type="number" min="1" max="10000" defaultValue={lesson.position} required className="mt-1 w-full rounded border p-2" /><FieldMessage name="position" fields={formFields[`lesson-${lesson.id}`] ?? {}} prefix={`lesson-${lesson.id}`} /></label>
          <label>Название<input name="title" {...fieldAccessibility("title", formFields[`lesson-${lesson.id}`] ?? {}, `lesson-${lesson.id}`)} minLength={3} maxLength={120} defaultValue={lesson.title} required className="mt-1 w-full rounded border p-2" /><FieldMessage name="title" fields={formFields[`lesson-${lesson.id}`] ?? {}} prefix={`lesson-${lesson.id}`} /></label>
          <label className="sm:col-span-2">Описание<textarea name="description" {...fieldAccessibility("description", formFields[`lesson-${lesson.id}`] ?? {}, `lesson-${lesson.id}`)} maxLength={2000} defaultValue={lesson.description ?? ""} className="mt-1 w-full rounded border p-2" /><FieldMessage name="description" fields={formFields[`lesson-${lesson.id}`] ?? {}} prefix={`lesson-${lesson.id}`} /></label>
          <DurationFields seconds={lesson.durationSeconds} fields={formFields[`lesson-${lesson.id}`] ?? {}} prefix={`lesson-${lesson.id}`} />
          <label className="flex items-center gap-2 self-end"><input type="checkbox" name="isPreview" defaultChecked={lesson.isPreview} /> Превью</label>
          <button type="submit" disabled={busy || uploading !== null} className="rounded border px-4 py-2 font-semibold disabled:opacity-50">Сохранить урок</button>
          <button type="button" onClick={() => void remove(lesson)} disabled={busy || uploading !== null} className="rounded border border-red-300 px-4 py-2 font-semibold text-red-800 disabled:opacity-50">Удалить урок</button>
        </form>
        <form action={(formData) => upload(lesson.id, formData)} className="mt-4 flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-end">
          <label className="flex-1 text-sm font-semibold">{lesson.hasVideo ? "Заменить видео" : "Загрузить видео"} · до {Math.round(maximumBytes / (1024 * 1024))} МБ<input name="video" type="file" aria-invalid={Boolean(uploadErrors[lesson.id])} aria-describedby={uploadErrors[lesson.id] ? `video-error-${lesson.id}` : undefined} accept="video/mp4,video/webm,.mp4,.webm" required className="mt-1 block w-full text-sm" /></label>
          <button type="submit" disabled={busy || uploading !== null} className="rounded bg-zinc-800 px-4 py-2 font-semibold text-white disabled:opacity-50">{uploading === lesson.id ? "Обрабатываем…" : "Отправить видео"}</button>
        </form>
        {uploading === lesson.id && <div className="mt-2" role="status">
          <label className="block text-sm" htmlFor={`upload-progress-${lesson.id}`}>Загрузка и обработка · {uploadProgress}%</label>
          <progress id={`upload-progress-${lesson.id}`} className="w-full" max={100} value={uploadProgress} />
        </div>}
        {uploadErrors[lesson.id] && <p id={`video-error-${lesson.id}`} role="alert" className="text-sm text-red-700">{uploadErrors[lesson.id]}</p>}
        {lesson.hasVideo && <video controls preload="metadata" playsInline poster={lesson.hasPoster ? `/api/lessons/${lesson.id}/poster` : undefined} aria-label={`Предпросмотр урока: ${lesson.title}`} className="mt-4 aspect-video w-full max-w-xl rounded-lg bg-black" src={`/api/lessons/${lesson.id}/video`} />}
        <div className="mt-4 border-t pt-3">
          <button type="button" onClick={() => void toggleTranscript(lesson.id)} className="text-sm font-semibold text-red-800 underline">{transcriptOpen.includes(lesson.id) ? "Скрыть расшифровку и AI-помощник" : "Настроить расшифровку и AI-помощник"}</button>
          {transcriptOpen.includes(lesson.id) && <div className="mt-3 space-y-3">
            <p className="text-sm text-zinc-600">Вставьте текст WebVTT с таймкодами. Например: WEBVTT, пустая строка, затем <code>00:00:12.000 --&gt; 00:00:18.000</code> и текст фрагмента. Помощник ищет ответы только в этой расшифровке.</p>
            <label className="block text-sm font-semibold">Расшифровка WebVTT<textarea value={transcripts[lesson.id] ?? ""} onChange={(event) => setTranscripts((current) => ({ ...current, [lesson.id]: event.target.value }))} rows={10} maxLength={200000} disabled={transcriptBusy === lesson.id} placeholder="WEBVTT\n\n00:00:00.000 --> 00:00:08.000\nТекст первого фрагмента" className="mt-1 w-full rounded-lg border p-3 font-mono text-xs disabled:opacity-60" /></label>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void saveTranscript(lesson.id)} disabled={transcriptBusy === lesson.id} className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{transcriptBusy === lesson.id ? "Загружаем…" : "Сохранить расшифровку"}</button>
              <button type="button" onClick={() => void removeTranscript(lesson.id)} disabled={transcriptBusy === lesson.id} className="rounded-lg border px-4 py-2 text-sm font-semibold disabled:opacity-50">Удалить</button>
            </div>
          </div>}
        </div>
      </li>)}
    </ol> : <p className="rounded-xl border bg-white p-5 text-zinc-600">Уроков пока нет. Создайте первый урок выше.</p>}
  </div>;
}
