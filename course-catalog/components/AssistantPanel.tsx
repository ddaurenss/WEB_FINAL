"use client";
import { useState } from "react";
import Link from "next/link";
type CourseRef = { courseId: string; title: string; reason?: string; score?: number };
export function AssistantPanel() {
  const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [error, setError] = useState(""); const [results, setResults] = useState<CourseRef[]>([]); const [answer, setAnswer] = useState("");
  async function submit(path: string) {
    setBusy(true); setError(""); setResults([]); setAnswer("");
    try {
      const response = path === "/api/search" ? await fetch(`${path}?q=${encodeURIComponent(text)}`) : await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(path.endsWith("recommend") ? { interests: text } : { question: text }) });
      const body = await response.json(); if (!response.ok) throw new Error(body.detail ?? `Ошибка ${response.status}`);
      if (path.endsWith("ask")) { setAnswer(body.answer); setResults(body.sources ?? []); }
      else setResults((body.recommendations ?? body.results ?? []).map((item: CourseRef) => ({ ...item, title: item.title ?? item.courseId })));
    } catch (err) { setError(err instanceof Error ? err.message : "Запрос не выполнен"); }
    finally { setBusy(false); }
  }
  return <div className="space-y-4 rounded-2xl border bg-white p-6 shadow-sm">
    <label className="block font-semibold">Интересы или вопрос<textarea value={text} onChange={(e) => setText(e.target.value)} minLength={3} maxLength={500} rows={4} className="mt-2 w-full rounded-lg border p-3 font-normal" placeholder="Например: хочу изучить backend и безопасность" /></label>
    <div className="flex flex-wrap gap-2"><button disabled={busy} onClick={() => void submit("/api/assistant/recommend")} className="rounded-lg bg-red-600 px-4 py-2 text-white disabled:opacity-50">Рекомендации</button><button disabled={busy} onClick={() => void submit("/api/search")} className="rounded-lg border px-4 py-2 disabled:opacity-50">Поиск</button><button disabled={busy} onClick={() => void submit("/api/assistant/ask")} className="rounded-lg border px-4 py-2 disabled:opacity-50">Спросить</button></div>
    {busy && <p aria-live="polite">Ищем…</p>}{error && <p role="alert" className="text-red-700">{error}</p>}{answer && <p className="rounded-lg bg-zinc-50 p-4">{answer}</p>}
    {results.length > 0 && <ul className="divide-y">{results.map((item) => <li key={item.courseId} className="py-3"><Link className="font-semibold text-red-700 underline" href={`/courses/${encodeURIComponent(item.courseId)}`}>{item.title}</Link>{(item.reason || item.score !== undefined) && <p className="mt-1 text-sm text-zinc-600">{item.reason ?? `Совпадение: ${Math.round((item.score ?? 0) * 100)}%`}</p>}</li>)}</ul>}
  </div>;
}
