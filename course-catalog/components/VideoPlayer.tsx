"use client";

import { useState } from "react";

export default function VideoPlayer({ lessonId, title }: { lessonId: string; title: string }) {
  const [failed, setFailed] = useState(false);
  return <div>
    <video
      controls
      preload="metadata"
      playsInline
      aria-label={`Видео урока: ${title}`}
      className="aspect-video w-full rounded-xl bg-black"
      src={`/api/lessons/${encodeURIComponent(lessonId)}/video`}
      onError={() => setFailed(true)}
      onCanPlay={() => setFailed(false)}
    />
    {failed && <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">Видео не загрузилось. Обновите страницу или вернитесь к курсу и попробуйте снова.</p>}
  </div>;
}
