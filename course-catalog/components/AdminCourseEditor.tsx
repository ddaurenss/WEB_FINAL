"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FieldMessage } from "@/components/FieldMessage";
import { fieldAccessibility, readFormProblem, type FormErrors } from "@/lib/form-problem";

type Course = { id: string; title: string; description: string; credits: number; level: string; isElective: boolean };

export function AdminCourseEditor({ course }: { course: Course }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<FormErrors>({});
  const router = useRouter();
  const prefix = `edit-course-${course.id}`;

  async function save(formData: FormData) {
    setBusy(true); setError(""); setMessage(""); setFields({});
    const payload = {
      title: String(formData.get("title") ?? "").trim(),
      description: String(formData.get("description") ?? "").trim(),
      credits: Number(formData.get("credits")),
      level: String(formData.get("level") ?? "beginner"),
      isElective: formData.get("isElective") === "on",
    };
    try {
      const response = await fetch(`/api/admin/courses/${encodeURIComponent(course.id)}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) {
        const problem = await readFormProblem(response);
        setFields(problem.fields);
        if (Object.keys(problem.fields).length) return;
        throw new Error(problem.message);
      }
      setMessage("Изменения сохранены.");
      router.refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось сохранить курс"); }
    finally { setBusy(false); }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void save(new FormData(event.currentTarget));
  }

  async function remove() {
    if (!window.confirm(`Удалить курс «${course.title}»?`)) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const response = await fetch(`/api/admin/courses/${encodeURIComponent(course.id)}`, { method: "DELETE" });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string; title?: string };
        throw new Error(body.detail ?? body.title ?? `Ошибка ${response.status}`);
      }
      router.refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось удалить курс"); }
    finally { setBusy(false); }
  }

  return <details className="rounded-lg border bg-white p-3">
    <summary className="cursor-pointer font-semibold">Редактировать курс</summary>
    <form onSubmit={submit} className="mt-3 grid gap-3 sm:grid-cols-2">
      <label>Название<input name="title" defaultValue={course.title} minLength={3} maxLength={120} required {...fieldAccessibility("title", fields, prefix)} className="mt-1 w-full rounded border px-3 py-2" /><FieldMessage name="title" fields={fields} prefix={prefix} /></label>
      <label>Кредиты<input name="credits" type="number" defaultValue={course.credits} min={1} max={100} required {...fieldAccessibility("credits", fields, prefix)} className="mt-1 w-full rounded border px-3 py-2" /><FieldMessage name="credits" fields={fields} prefix={prefix} /></label>
      <label className="sm:col-span-2">Описание<textarea name="description" defaultValue={course.description} maxLength={2000} {...fieldAccessibility("description", fields, prefix)} className="mt-1 w-full rounded border px-3 py-2" /><FieldMessage name="description" fields={fields} prefix={prefix} /></label>
      <label>Уровень<select name="level" defaultValue={course.level} {...fieldAccessibility("level", fields, prefix)} className="mt-1 w-full rounded border px-3 py-2"><option value="beginner">Начальный</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select><FieldMessage name="level" fields={fields} prefix={prefix} /></label>
      <label className="flex items-center gap-2 self-end"><input type="checkbox" name="isElective" defaultChecked={course.isElective} /> Факультатив</label>
      <button type="submit" disabled={busy} className="rounded bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{busy ? "Сохраняем…" : "Сохранить изменения"}</button>
      <button type="button" onClick={() => void remove()} disabled={busy} className="rounded border border-red-300 px-4 py-2 font-semibold text-red-800 disabled:opacity-50">Удалить курс</button>
      {message && <p role="status" className="text-sm text-green-800 sm:col-span-2">{message}</p>}
      {error && <p role="alert" className="text-sm text-red-700 sm:col-span-2">{error}</p>}
    </form>
  </details>;
}
