"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FieldMessage } from "@/components/FieldMessage";
import { fieldAccessibility, readFormProblem, type FormErrors } from "@/lib/form-problem";

export function AdminCourseCreate() {
  const [error, setError] = useState("");
  const [fields, setFields] = useState<FormErrors>({});
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const prefix = "create-course";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true); setError(""); setFields({});
    try {
      const response = await fetch("/api/admin/courses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        id: data.get("id"), title: data.get("title"), description: data.get("description"),
        credits: Number(data.get("credits")), level: data.get("level"), isElective: data.get("isElective") === "on",
      }) });
      if (!response.ok) {
        const problem = await readFormProblem(response);
        if (response.status === 409) problem.fields.id = "Курс с таким ID уже существует";
        setFields(problem.fields);
        if (!Object.keys(problem.fields).length) setError(problem.message);
        return;
      }
      form.reset(); router.refresh();
    } catch { setError("Не удалось создать курс. Попробуйте ещё раз."); }
    finally { setBusy(false); }
  }
  const attrs = (name: string) => fieldAccessibility(name, fields, prefix);
  const message = (name: string) => <FieldMessage name={name} fields={fields} prefix={prefix} />;
  return <form onSubmit={submit} className="grid gap-3 rounded-xl border bg-white p-5 sm:grid-cols-2">
    <h2 className="font-bold sm:col-span-2">Добавить курс</h2>
    <label>ID<input name="id" pattern="[a-z0-9]+(-[a-z0-9]+)*" maxLength={64} required {...attrs("id")} className="mt-1 w-full rounded border p-2" />
      <span className="text-xs text-zinc-500">Латиница в нижнем регистре, слова через дефис.</span>{message("id")}</label>
    <label>Название<input name="title" minLength={3} maxLength={120} required {...attrs("title")} className="mt-1 w-full rounded border p-2" />{message("title")}</label>
    <label className="sm:col-span-2">Описание<textarea name="description" maxLength={2000} {...attrs("description")} className="mt-1 w-full rounded border p-2" />{message("description")}</label>
    <label>Кредиты<input name="credits" type="number" min="1" max="100" required {...attrs("credits")} className="mt-1 w-full rounded border p-2" />{message("credits")}</label>
    <label>Уровень<select name="level" {...attrs("level")} className="mt-1 w-full rounded border p-2"><option value="beginner">Начальный</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select>{message("level")}</label>
    <label className="flex items-center gap-2"><input name="isElective" type="checkbox" /> Факультатив</label>
    <button disabled={busy} className="rounded bg-red-600 px-4 py-2 text-white disabled:opacity-50">{busy ? "Создаём…" : "Создать курс"}</button>
    {error && <p role="alert" className="text-red-700 sm:col-span-2">{error}</p>}
  </form>;
}
