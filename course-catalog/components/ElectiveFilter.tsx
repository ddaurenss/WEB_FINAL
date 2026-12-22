"use client";

import Link from "next/link";
import { useState } from "react";
import useSWR from "swr";
import type { Course } from "@/lib/courses";

async function fetcher(url: string): Promise<Course[]> {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error("Courses unavailable");
  return response.json();
}

export function ElectiveFilter() {
  const [onlyElective, setOnlyElective] = useState(false);
  const query = onlyElective ? "?is_elective=true" : "";
  const { data, error, isLoading, mutate } = useSWR(`/api/courses${query}`, fetcher);
  return <div className="space-y-5">
    <label className="flex items-center gap-2">
      <input type="checkbox" checked={onlyElective} onChange={event => setOnlyElective(event.target.checked)} />
      Только элективные курсы
    </label>
    {error && <div role="alert" className="space-y-3 rounded-xl border p-4">
      <p>Не удалось загрузить курсы. Проверьте соединение.</p>
      <button type="button" onClick={() => void mutate()} className="rounded-md border px-4 py-2">Повторить</button>
    </div>}
    {isLoading && !error && <p role="status">Загружаем курсы…</p>}
    {!error && data?.length === 0 && <p>Курсы не найдены. Измените фильтр.</p>}
    {!error && data && <ul className="space-y-3">{data.map(course =>
      <li key={course.id} className="rounded-xl border bg-white p-4">
        <Link href={`/courses/${encodeURIComponent(course.id)}`} className="font-semibold hover:text-red-600">{course.title}</Link>
        {" · "}{course.credits} кредитов{course.isElective && " · элективный"}
      </li>)}</ul>}
  </div>;
}
