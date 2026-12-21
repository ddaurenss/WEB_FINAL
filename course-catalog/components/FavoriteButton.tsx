"use client";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
export function FavoriteButton({ courseId }: { courseId: string }) {
  const [saved, setSaved] = useState(false); const [pending, setPending] = useState(false); const [message, setMessage] = useState(""); const router = useRouter();
  const pathname = usePathname();
  useEffect(() => { let active = true; void fetch(`/api/favorites/${encodeURIComponent(courseId)}`).then(async (r) => { if (r.ok) { const body = await r.json(); if (active) setSaved(Boolean(body.favorited)); } }).catch(() => undefined); return () => { active = false; }; }, [courseId]);
  async function toggle() {
    setPending(true); setMessage("");
    try {
      const response = await fetch(`/api/favorites/${encodeURIComponent(courseId)}`, { method: saved ? "DELETE" : "POST" });
      if (response.status === 401) { router.push(`/login?next=${encodeURIComponent(`/courses/${courseId}`)}`); return; }
      if (!response.ok) throw new Error(response.status === 403 ? "Только студенты могут сохранять курсы" : `Ошибка ${response.status}`);
      setSaved(!saved);
      if (saved && pathname === "/favorites") router.refresh();
    } catch (e) { setMessage(e instanceof Error ? e.message : "Не удалось изменить избранное"); }
    finally { setPending(false); }
  }
  return <div><button type="button" onClick={() => void toggle()} disabled={pending} aria-pressed={saved} className="rounded-lg border px-3 py-2 text-sm font-semibold disabled:opacity-50">{pending ? "Сохраняем…" : saved ? "★ В избранном" : "☆ В избранное"}</button>{message && <p role="alert" className="mt-1 text-xs text-red-700">{message}</p>}</div>;
}
