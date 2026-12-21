"use client";

import { useState } from "react";
import { useEffect, useRef } from "react";

export default function VideoPlayer({ lessonId, title, resumeAt = 0, canSavePosition = false, poster = null }: { lessonId: string; title: string; resumeAt?: number; canSavePosition?: boolean; poster?: string | null }) {
  const [failed, setFailed] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const lastSavedAt = useRef(0);
  const appliedResume = useRef(false);

  useEffect(() => {
    const seek = (event: Event) => {
      const video = videoRef.current;
      const seconds = (event as CustomEvent<unknown>).detail;
      if (!video || typeof seconds !== "number" || !Number.isFinite(seconds)) return;
      const apply = () => { video.currentTime = Math.max(0, Math.min(seconds, Math.max(0, video.duration - 1))); };
      if (video.readyState >= 1) apply();
      else video.addEventListener("loadedmetadata", apply, { once: true });
      video.scrollIntoView({ behavior: "smooth", block: "center" });
      void video.play().catch(() => undefined);
    };
    window.addEventListener("courseCatalog:seek", seek);
    return () => window.removeEventListener("courseCatalog:seek", seek);
  }, []);

  async function savePosition(force = false) {
    const video = videoRef.current;
    if (!canSavePosition || !video || !Number.isFinite(video.currentTime)) return;
    const now = Date.now();
    const seconds = Math.floor(video.currentTime);
    if (seconds < 1 || (!force && now - lastSavedAt.current < 10_000)) return;
    lastSavedAt.current = now;
    try {
      await fetch(`/api/lessons/${encodeURIComponent(lessonId)}/position`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ positionSeconds: seconds }),
        keepalive: force,
      });
    } catch {
      // Playback stays usable if a background progress save fails.
    }
  }

  return <div>
    <video
      ref={videoRef}
      controls
      preload="metadata"
      playsInline
      poster={poster ?? undefined}
      aria-label={`Видео урока: ${title}`}
      className="aspect-video w-full rounded-xl bg-black"
      src={`/api/lessons/${encodeURIComponent(lessonId)}/video`}
      onError={() => setFailed(true)}
      onCanPlay={() => setFailed(false)}
      onLoadedMetadata={(event) => {
        const video = event.currentTarget;
        if (!appliedResume.current && resumeAt > 0 && resumeAt < video.duration - 10) {
          video.currentTime = resumeAt;
          appliedResume.current = true;
        }
      }}
      onTimeUpdate={() => void savePosition()}
      onPause={() => void savePosition(true)}
      onSeeked={() => void savePosition(true)}
    />
    {canSavePosition && resumeAt > 0 && <p className="mt-2 text-xs text-zinc-500">Позиция просмотра сохранена. Видео продолжится примерно с {Math.floor(resumeAt / 60)}:{String(resumeAt % 60).padStart(2, "0")}.</p>}
    {failed && <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">Видео не загрузилось. Обновите страницу или вернитесь к курсу и попробуйте снова.</p>}
  </div>;
}
