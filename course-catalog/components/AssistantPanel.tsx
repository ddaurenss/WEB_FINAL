"use client";

import { useState } from "react";
import Link from "next/link";

type CatalogCourse = { id: string; title: string; description: string; level: string };
type CourseRef = { courseId: string; title?: string; reason?: string; score?: number };
type CourseCard = { id: string; title: string; description?: string; level?: string; reason?: string };

const levelNames: Record<string, string> = {
  beginner: "Начальный",
  intermediate: "Средний",
  advanced: "Продвинутый",
};

function Recommendations({ courses, heading }: { courses: CourseCard[]; heading: string }) {
  if (!courses.length) return null;
  return (
    <section className="space-y-3">
      <h2 className="text-xl font-bold">{heading}</h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {courses.map((course) => (
          <li key={course.id} className="flex flex-col gap-3 rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
            {course.level && <span className="self-start rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-800">{levelNames[course.level] ?? course.level}</span>}
            <h3 className="font-bold text-zinc-900">{course.title}</h3>
            {(course.reason || course.description) && <p className="text-sm text-zinc-600">{course.reason || course.description}</p>}
            <Link href={`/courses/${encodeURIComponent(course.id)}`} className="mt-auto self-start rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-600">
              Перейти к курсу
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AssistantPanel({ catalog }: { catalog: CatalogCourse[] }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [results, setResults] = useState<CourseCard[]>([]);
  const [answer, setAnswer] = useState("");
  const [resultHeading, setResultHeading] = useState("");
  const [searched, setSearched] = useState(false);
  const basic = catalog.filter((course) => course.level === "beginner")
    .concat(catalog.filter((course) => course.level !== "beginner")).slice(0, 2);

  async function submit(path: string) {
    if (text.trim().length < 3) {
      setError("Напишите хотя бы 3 символа.");
      return;
    }
    setBusy(true);
    setError("");
    setResults([]);
    setAnswer("");
    setSearched(false);
    try {
      const query = text.trim();
      const response = path === "/api/search"
        ? await fetch(`${path}?q=${encodeURIComponent(query)}`)
        : await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(path.endsWith("recommend") ? { interests: query } : { question: query }) });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : `Ошибка ${response.status}`);
      const refs: CourseRef[] = path.endsWith("ask") ? (body.sources ?? []) : (body.recommendations ?? body.results ?? []);
      const byId = new Map(catalog.map((course) => [course.id, course]));
      setResults(refs.filter((item) => byId.has(item.courseId)).slice(0, 2).map((item) => ({
        id: item.courseId,
        title: byId.get(item.courseId)?.title ?? item.title ?? item.courseId,
        level: byId.get(item.courseId)?.level,
        description: byId.get(item.courseId)?.description,
        reason: item.reason,
      })));
      if (path.endsWith("ask")) setAnswer(body.answer ?? "");
      setResultHeading(path.endsWith("recommend") ? "Подборка для вас" : "Подходящие курсы");
      setSearched(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Запрос не выполнен");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <Recommendations courses={basic} heading="Два курса для начала" />
      <div className="space-y-4 rounded-2xl border bg-white p-6 shadow-sm">
        <label className="block font-semibold">
          Интересы или вопрос
          <textarea value={text} onChange={(e) => setText(e.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                if (!busy) void submit("/api/search");
              }
            }} maxLength={500} rows={3}
            className="mt-2 w-full rounded-lg border p-3 font-normal" placeholder="Например, хочу изучить backend и безопасность" />
        </label>
        <div className="flex flex-wrap gap-2">
          <button disabled={busy} onClick={() => void submit("/api/assistant/recommend")} className="rounded-lg bg-red-600 px-4 py-2 text-white disabled:opacity-50">Подобрать курсы</button>
          <button disabled={busy} onClick={() => void submit("/api/search")} className="rounded-lg border px-4 py-2 disabled:opacity-50">Поиск</button>
          <button disabled={busy} onClick={() => void submit("/api/assistant/ask")} className="rounded-lg border px-4 py-2 disabled:opacity-50">Спросить</button>
        </div>
        {busy && <p aria-live="polite">Ищем…</p>}
        {error && <p role="alert" className="text-red-700">{error}</p>}
        {answer && <p className="rounded-lg bg-zinc-50 p-4">{answer}</p>}
      </div>
      {searched && (results.length ? <Recommendations courses={results} heading={resultHeading} /> : <p role="status" className="text-zinc-600">Подходящих курсов не найдено. Попробуйте изменить запрос.</p>)}
    </div>
  );
}
