"use client";

import { useState, type FormEvent } from "react";

type Citation = { startSeconds: number; endSeconds: number; text: string };
type Answer = { answer: string; citations: Citation[]; mode: string };

function clock(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}` : `${minutes}:${String(rest).padStart(2, "0")}`;
}

export function LessonAssistant({ lessonId }: { lessonId: string }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setAnswer(null);
    try {
      const response = await fetch(`/api/lessons/${encodeURIComponent(lessonId)}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
      });
      const body = await response.json().catch(() => ({})) as Answer & { detail?: string };
      if (!response.ok) throw new Error(body.detail ?? `Ошибка ${response.status}`);
      setAnswer(body);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось получить ответ.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="rounded-xl border bg-zinc-50 p-4 sm:p-5" aria-labelledby="lesson-assistant-title">
    <h3 id="lesson-assistant-title" className="font-bold">Спросить по этому уроку</h3>
    <p className="mt-1 text-sm text-zinc-600">Помощник отвечает по расшифровке видео и показывает фрагменты с привязкой ко времени.</p>
    <form onSubmit={ask} className="mt-3 flex flex-col gap-2 sm:flex-row">
      <label className="sr-only" htmlFor="lesson-question">Вопрос по уроку</label>
      <input id="lesson-question" value={question} onChange={(event) => setQuestion(event.target.value)} minLength={3} maxLength={500} required placeholder="Например: как работает useEffect?" className="min-w-0 flex-1 rounded-lg border bg-white px-3 py-2" />
      <button type="submit" disabled={busy} className="rounded-lg bg-zinc-900 px-4 py-2 font-semibold text-white disabled:opacity-50">{busy ? "Ищу в уроке…" : "Спросить"}</button>
    </form>
    {error && <p role="alert" className="mt-3 text-sm text-red-800">{error}</p>}
    {answer && <div className="mt-4 border-t pt-4">
      <p className="whitespace-pre-wrap leading-relaxed">{answer.answer}</p>
      {answer.citations.length > 0 && <ul className="mt-3 space-y-2" aria-label="Фрагменты расшифровки">
        {answer.citations.map((citation, index) => <li key={`${citation.startSeconds}-${index}`}>
          <button type="button" onClick={() => window.dispatchEvent(new CustomEvent("courseCatalog:seek", { detail: citation.startSeconds }))} className="text-left text-sm text-red-800 underline decoration-red-300 underline-offset-2 hover:decoration-red-800">
            <span className="font-semibold">{clock(citation.startSeconds)}–{clock(citation.endSeconds)}:</span> {citation.text}
          </button>
        </li>)}
      </ul>}
      <p className="mt-3 text-xs text-zinc-500">Источник: материалы текущего урока · режим {answer.mode === "live" ? "AI" : "демо"}</p>
    </div>}
  </section>;
}
