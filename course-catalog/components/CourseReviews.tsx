"use client";

import { useEffect, useState } from "react";
import { FieldMessage } from "@/components/FieldMessage";
import { fieldAccessibility, readFormProblem, type FormErrors } from "@/lib/form-problem";

type Review = { id: number; studentName: string; rating: number; body: string; createdAt: string };

export function CourseReviews({ courseId, canReview }: { courseId: string; canReview: boolean }) {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [rating, setRating] = useState("5");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(true);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [fields, setFields] = useState<FormErrors>({});
  const prefix = `review-${courseId}`;

  async function load() {
    const response = await fetch(`/api/courses/${encodeURIComponent(courseId)}/reviews`, { cache: "no-store" });
    if (!response.ok) throw new Error("reviews unavailable");
    setReviews(await response.json() as Review[]);
  }

  useEffect(() => {
    let alive = true;
    void Promise.all([
      fetch(`/api/courses/${encodeURIComponent(courseId)}/reviews`, { cache: "no-store" }).then((r) => r.ok ? r.json() as Promise<Review[]> : []),
      canReview ? fetch(`/api/courses/${encodeURIComponent(courseId)}/reviews/me`, { cache: "no-store" }).then((r) => r.ok ? r.json() as Promise<Review | null> : null) : Promise.resolve(null),
    ]).then(([items, own]) => {
      if (!alive) return;
      setReviews(items);
      if (own) { setRating(String(own.rating)); setBody(own.body); }
    }).catch(() => { if (alive) setMessage("Отзывы временно недоступны."); }).finally(() => { if (alive) setBusy(false); });
    return () => { alive = false; };
  }, [canReview, courseId]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setMessage(""); setFields({});
    try {
      const response = await fetch(`/api/courses/${encodeURIComponent(courseId)}/reviews`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ rating: Number(rating), body }),
      });
      if (!response.ok) {
        const problem = await readFormProblem(response);
        setFields(problem.fields);
        if (Object.keys(problem.fields).length) return;
        throw new Error(problem.message);
      }
      setMessage("Отзыв сохранён.");
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Не удалось сохранить отзыв.");
    } finally {
      setPending(false);
    }
  }

  return <section className="space-y-4 rounded-2xl border bg-white p-5 sm:p-6" aria-labelledby="reviews-title">
    <div className="flex flex-wrap items-end justify-between gap-2"><div><p className="text-xs font-bold uppercase tracking-widest text-red-700">Опыт студентов</p><h2 id="reviews-title" className="mt-1 text-xl font-bold">Отзывы и оценки</h2></div><span className="text-sm text-zinc-500">{reviews.length} опубликовано</span></div>
    {canReview && <form onSubmit={submit} className="grid gap-3 rounded-xl border border-red-100 bg-red-50/50 p-4 sm:grid-cols-[140px_1fr_auto] sm:items-end">
      <label className="text-sm font-semibold">Оценка<select value={rating} onChange={(event) => setRating(event.target.value)} {...fieldAccessibility("rating", fields, prefix)} className="mt-1 w-full rounded-lg border bg-white px-3 py-2">{[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{"★".repeat(value)} ({value})</option>)}</select><FieldMessage name="rating" fields={fields} prefix={prefix} /></label>
      <label className="text-sm font-semibold">Ваш отзыв<textarea value={body} onChange={(event) => setBody(event.target.value)} minLength={10} maxLength={1000} rows={2} required {...fieldAccessibility("body", fields, prefix)} placeholder="Поделитесь, что оказалось полезным…" className="mt-1 w-full resize-y rounded-lg border bg-white px-3 py-2" /><FieldMessage name="body" fields={fields} prefix={prefix} /></label>
      <button type="submit" disabled={pending} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{pending ? "Сохраняем…" : "Сохранить отзыв"}</button>
    </form>}
    {message && <p role="status" className="text-sm text-zinc-600">{message}</p>}
    {busy ? <p role="status" className="text-sm text-zinc-500">Загружаем отзывы…</p> : reviews.length ? <ul className="divide-y">{reviews.map((review) => <li key={review.id} className="py-4"><div className="flex flex-wrap items-center justify-between gap-2"><p className="font-semibold">{review.studentName}</p><span className="text-amber-600" aria-label={`Оценка ${review.rating} из 5`}>{"★".repeat(review.rating)}{"☆".repeat(5 - review.rating)}</span></div><p className="mt-2 leading-relaxed text-zinc-700">{review.body}</p><time className="mt-2 block text-xs text-zinc-500" dateTime={review.createdAt}>{new Date(review.createdAt).toLocaleDateString("ru-RU")}</time></li>)}</ul> : <p className="rounded-lg bg-zinc-50 p-4 text-sm text-zinc-600">Пока нет опубликованных отзывов.</p>}
  </section>;
}
