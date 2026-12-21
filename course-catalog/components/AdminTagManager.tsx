"use client";

import { useEffect, useState } from "react";

type Tag = { id: number; slug: string; name: string };

export function AdminTagManager() {
  const [tags, setTags] = useState<Tag[]>([]);
  const [slug, setSlug] = useState("");
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);
  async function load() {
    const response = await fetch("/api/tags", { cache: "no-store" });
    if (!response.ok) throw new Error("Не удалось загрузить темы");
    setTags(await response.json() as Tag[]);
  }
  useEffect(() => {
    let active = true;
    void fetch("/api/tags", { cache: "no-store" }).then(async (response) => {
      if (!response.ok) throw new Error("Не удалось загрузить темы");
      return await response.json() as Tag[];
    }).then((rows) => { if (active) setTags(rows); }).catch(() => { if (active) setMessage("Не удалось загрузить темы."); });
    return () => { active = false; };
  }, []);
  async function create(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/admin/tags", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ slug, name }) });
      if (!response.ok) throw new Error("Не удалось создать тему. Проверьте slug и права администратора.");
      setSlug(""); setName(""); await load(); setMessage("Тема добавлена.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Ошибка создания темы."); }
    finally { setPending(false); }
  }
  async function remove(tag: Tag) {
    const response = await fetch(`/api/admin/tags/${tag.id}`, { method: "DELETE" });
    if (!response.ok) { setMessage("Не удалось удалить тему."); return; }
    setTags((current) => current.filter((item) => item.id !== tag.id));
  }
  return <div className="space-y-5">
    <form onSubmit={create} className="grid gap-3 rounded-xl border bg-white p-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <label className="text-sm font-semibold">Slug<input required minLength={2} maxLength={64} pattern="[a-z0-9]+(-[a-z0-9]+)*" value={slug} onChange={(event) => setSlug(event.target.value)} placeholder="data-science" className="mt-1 w-full rounded-lg border px-3 py-2" /></label>
      <label className="text-sm font-semibold">Название<input required minLength={2} maxLength={80} value={name} onChange={(event) => setName(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2" /></label>
      <button type="submit" disabled={pending} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">Добавить</button>
    </form>
    {message && <p role="status" className="text-sm text-zinc-600">{message}</p>}
    <ul className="space-y-2">{tags.map((tag) => <li key={tag.id} className="flex items-center justify-between rounded-xl border bg-white px-4 py-3"><span><strong>{tag.name}</strong><code className="ml-2 text-xs text-zinc-500">{tag.slug}</code></span><button type="button" onClick={() => void remove(tag)} className="text-sm font-semibold text-red-700 underline">Удалить</button></li>)}</ul>
  </div>;
}
