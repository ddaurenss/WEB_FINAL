"use client";

import { useEffect, useState } from "react";

type Review = { id: number; courseId: string; studentName: string; rating: number; body: string; isHidden: boolean; createdAt: string };

export function AdminReviewModeration() {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState<number | null>(null);
  useEffect(() => {
    void fetch("/api/admin/reviews", { cache: "no-store" }).then(async (response) => {
      if (!response.ok) throw new Error("forbidden");
      setReviews(await response.json() as Review[]);
    }).catch(() => setMessage("Не удалось загрузить отзывы."));
  }, []);
  async function toggle(review: Review) {
    setPending(review.id); setMessage("");
    try {
      const response = await fetch(`/api/admin/reviews/${review.id}/visibility?is_hidden=${!review.isHidden}`, { method: "PATCH" });
      if (!response.ok) throw new Error("Не удалось изменить видимость отзыва.");
      const updated = await response.json() as Review;
      setReviews((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (error) { setMessage(error instanceof Error ? error.message : "Ошибка модерирования."); }
    finally { setPending(null); }
  }
  return <section className="space-y-3">
    {message && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{message}</p>}
    {reviews.length ? <ul className="space-y-3">{reviews.map((review) => <li key={review.id} className="rounded-xl border bg-white p-4"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-bold">{review.studentName} · {"★".repeat(review.rating)}</p><p className="text-xs text-zinc-500">{review.courseId} · {new Date(review.createdAt).toLocaleDateString("ru-RU")}</p></div><button type="button" onClick={() => void toggle(review)} disabled={pending === review.id} className="rounded-lg border px-3 py-2 text-sm font-semibold disabled:opacity-50">{review.isHidden ? "Опубликовать" : "Скрыть"}</button></div><p className="mt-3 text-zinc-700">{review.body}</p><p className="mt-2 text-xs font-semibold text-zinc-500">{review.isHidden ? "Скрыт от каталога" : "Виден в каталоге"}</p></li>)}</ul> : <p className="rounded-xl border bg-white p-5 text-zinc-600">Отзывов пока нет.</p>}
  </section>;
}
