"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { Course } from "@/lib/courses";

type State = { liked: boolean; likes: number };

export default function LikeButton({ courseId, initialLikes, signedIn }: { courseId: string; initialLikes: number; signedIn: boolean }) {
  const [state, setState] = useState<State>({ liked: false, likes: initialLikes });
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!signedIn) return;
    void fetch(`/api/courses/${encodeURIComponent(courseId)}/like`, { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) return;
        const data = await response.json() as State;
        setState(data);
      }).catch(() => undefined);
  }, [courseId, signedIn]);

  async function handleClick() {
    setPending(true);
    setFailed(false);
    try {
      const response = await fetch(`/api/courses/${encodeURIComponent(courseId)}/like`, { method: state.liked ? "DELETE" : "POST" });
      if (!response.ok) throw new Error(`API error: ${response.status}`);
      const course = await response.json() as Course;
      setState({ liked: !state.liked, likes: course.likes });
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  if (!signedIn) return <Link href={`/login?next=${encodeURIComponent(`/courses/${courseId}`)}`} className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-800 underline">Войдите, чтобы поставить отметку</Link>;
  return <div>
    <button type="button" onClick={handleClick} disabled={pending} aria-pressed={state.liked} className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-red-700 disabled:opacity-50">
      {state.liked ? "♥ Отмечено" : "♡ Нравится"} · {state.likes}
    </button>
    {failed && <p role="alert" className="text-sm text-red-600">Не удалось обновить отметку. Повторите попытку.</p>}
  </div>;
}
