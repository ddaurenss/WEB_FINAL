"use client";
import { useState } from "react";
export function ProgressToggle({ lessonId }: { lessonId: number }) {
  const [complete, setComplete] = useState(false); const [pending, setPending] = useState(false); const [error, setError] = useState("");
  async function toggle() {
    setPending(true); setError("");
    try { const response = await fetch(`/api/lessons/${lessonId}/progress`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ completed: !complete }) }); if (!response.ok) throw new Error(); setComplete(!complete); }
    catch { setError("Не удалось сохранить прогресс. Попробуйте ещё раз."); } finally { setPending(false); }
  }
  return <div><button onClick={toggle} disabled={pending} className="rounded-lg bg-red-600 px-4 py-2 text-white disabled:opacity-50">{pending ? "Сохраняем…" : complete ? "✓ Пройдено (снять отметку)" : "Отметить пройденным"}</button>{error && <p role="alert" className="mt-2 text-red-700">{error}</p>}</div>;
}
