"use client";

import { useEffect, useState } from "react";

type Tag = { id: number; slug: string; name: string };

export function AdminCourseTags({ courseId, initial }: { courseId: string; initial: string[] }) {
  const [tags, setTags] = useState<Tag[]>([]);
  const [selected, setSelected] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    void fetch("/api/tags", { cache: "no-store" }).then((r) => r.ok ? r.json() as Promise<Tag[]> : []).then(setTags).catch(() => setMessage("Не удалось загрузить список тем."));
  }, []);
  async function save() {
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`/api/courses/${encodeURIComponent(courseId)}/tags`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(selected),
      });
      if (!response.ok) throw new Error("Не удалось сохранить темы. Проверьте права администратора.");
      setMessage("Темы курса обновлены.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Не удалось сохранить темы."); }
    finally { setBusy(false); }
  }
  return <section className="rounded-xl border bg-zinc-50 p-4">
    <h3 className="font-bold">Темы каталога</h3>
    {tags.length ? <div className="mt-3 flex flex-wrap gap-2">{tags.map((tag) => <label key={tag.id} className="flex items-center gap-2 rounded-full border bg-white px-3 py-1.5 text-sm"><input type="checkbox" checked={selected.includes(tag.slug)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, tag.slug] : current.filter((slug) => slug !== tag.slug))} />{tag.name}</label>)}</div> : <p className="mt-2 text-sm text-zinc-500">Тем пока нет. Добавьте их в управлении темами.</p>}
    <button type="button" onClick={save} disabled={busy} className="mt-3 rounded-lg border border-red-200 bg-white px-3 py-2 text-sm font-semibold text-red-800 disabled:opacity-50">{busy ? "Сохраняем…" : "Сохранить темы"}</button>
    {message && <p role="status" className="mt-2 text-sm text-zinc-600">{message}</p>}
  </section>;
}
