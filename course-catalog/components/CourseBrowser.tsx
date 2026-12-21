"use client";

import { useEffect, useState } from "react";
import CourseCard from "@/components/CourseCard";
import type { Course } from "@/lib/courses";

const PAGE_SIZE = 6;

export function CourseBrowser({ initial }: { initial: Course[] }) {
  const [courses, setCourses] = useState(initial);
  const [tags, setTags] = useState<Array<{ slug: string; name: string }>>([]);
  const [level, setLevel] = useState("");
  const [elective, setElective] = useState("");
  const [tag, setTag] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("popular");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(initial.length);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState(false);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    void fetch("/api/tags", { cache: "no-store" })
      .then((response) => response.ok ? response.json() as Promise<Array<{ slug: string; name: string }>> : [])
      .then(setTags)
      .catch(() => setTags([]));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE), sort });
    if (level) params.set("level", level);
    if (elective) params.set("is_elective", elective);
    if (tag) params.set("tag", tag);
    if (search.trim().length >= 2) params.set("q", search.trim());
    void fetch(`/api/courses?${params}`, { signal: controller.signal, cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error(`API ${response.status}`);
        const body = await response.json() as Course[];
        setCourses(body);
        setTotal(Number(response.headers.get("x-total-count") ?? body.length));
      })
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === "AbortError")) setError(true); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [level, elective, tag, search, sort, page, version]);

  const change = (apply: () => void) => { setBusy(true); setError(false); setPage(1); apply(); };
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return <section aria-label="Каталог курсов" className="space-y-5">
    <div className="grid gap-3 rounded-xl border bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
      <label className="text-sm font-semibold">Уровень
        <select value={level} onChange={(event) => change(() => setLevel(event.target.value))} className="mt-1 w-full rounded border px-3 py-2">
          <option value="">Все уровни</option><option value="beginner">Начальный</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option>
        </select>
      </label>
      <label className="text-sm font-semibold">Тип курса
        <select value={elective} onChange={(event) => change(() => setElective(event.target.value))} className="mt-1 w-full rounded border px-3 py-2">
          <option value="">Все курсы</option><option value="false">Обязательные</option><option value="true">Факультативы</option>
        </select>
      </label>
      <label className="text-sm font-semibold">Сортировка
        <select value={sort} onChange={(event) => change(() => setSort(event.target.value))} className="mt-1 w-full rounded border px-3 py-2">
          <option value="popular">По популярности</option><option value="title">По названию</option>
        </select>
      </label>
      <label className="text-sm font-semibold">Тема
        <select value={tag} onChange={(event) => change(() => setTag(event.target.value))} className="mt-1 w-full rounded border px-3 py-2">
          <option value="">Все темы</option>{tags.map((item) => <option key={item.slug} value={item.slug}>{item.name}</option>)}
        </select>
      </label>
      <label className="text-sm font-semibold">Поиск по каталогу
        <input value={search} onChange={(event) => change(() => setSearch(event.target.value))} placeholder="React, безопасность…" className="mt-1 w-full rounded border px-3 py-2" />
      </label>
    </div>

    {error ? <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-5 text-red-900">
      <p>Каталог сейчас недоступен. Проверьте соединение и повторите попытку.</p>
      <button type="button" onClick={() => { setBusy(true); setError(false); setVersion((value) => value + 1); }} className="mt-3 rounded border border-red-300 bg-white px-4 py-2 font-semibold">Повторить</button>
    </div> : busy ? <p role="status" className="py-5 text-zinc-600">Загружаем курсы…</p> : courses.length ? <>
      <p className="text-sm text-zinc-600">Найдено курсов: {total}</p>
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {courses.map((course) => <CourseCard key={course.id} id={course.id} title={course.title} description={course.description} credits={course.credits} likes={course.likes} level={course.level} lessonsCount={course.lessonsCount} durationSeconds={course.durationSeconds} ratingAverage={course.ratingAverage} ratingCount={course.ratingCount} tags={course.tags} />)}
      </div>
      <nav aria-label="Страницы каталога" className="flex items-center justify-between gap-3">
        <button type="button" disabled={page <= 1} onClick={() => { setBusy(true); setPage((value) => Math.max(1, value - 1)); }} className="rounded border px-4 py-2 disabled:opacity-50">Назад</button>
        <span aria-live="polite" className="text-sm">Страница {page} из {pages}</span>
        <button type="button" disabled={page >= pages} onClick={() => { setBusy(true); setPage((value) => Math.min(pages, value + 1)); }} className="rounded border px-4 py-2 disabled:opacity-50">Далее</button>
      </nav>
    </> : <p className="rounded-xl border bg-white p-6 text-zinc-600">По выбранным условиям курсов нет.</p>}
  </section>;
}
