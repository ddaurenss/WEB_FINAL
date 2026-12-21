"use client";

import { useEffect, useState } from "react";

export function CourseLiveCounters({ courseId, likes: initialLikes, enrolled: initialEnrolled }: { courseId: string; likes: number; enrolled: number }) {
  const [likes, setLikes] = useState(initialLikes);
  const [enrolled, setEnrolled] = useState(initialEnrolled);
  const [status, setStatus] = useState("Подключаем live-счётчики…");

  useEffect(() => {
    let socket: WebSocket | undefined;
    let stopped = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let delay = 1000;

    async function refresh() {
      try {
        const response = await fetch(`/api/courses/${encodeURIComponent(courseId)}/live`, { cache: "no-store" });
        if (!response.ok) throw new Error("live counters unavailable");
        const data = await response.json() as { likes: number; enrolled: number };
        if (!stopped) { setLikes(data.likes); setEnrolled(data.enrolled); }
      } catch { if (!stopped) setStatus("Обновляем соединение…"); }
    }

    async function connect() {
      if (stopped) return;
      setStatus("Подключаемся…");
      try {
        const ticketResponse = await fetch("/api/ws/ticket", { method: "POST" });
        if (ticketResponse.status === 401) { setStatus("Войдите, чтобы включить live-обновления"); return; }
        if (!ticketResponse.ok) throw new Error("ticket unavailable");
        const { ticket } = await ticketResponse.json() as { ticket: string };
        if (stopped) return;
        const configuredWsUrl = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
        const wsBase = new URL(configuredWsUrl);
        if (wsBase.protocol === "https:") wsBase.protocol = "wss:";
        if (wsBase.protocol === "http:") wsBase.protocol = "ws:";
        if (wsBase.pathname === "/") wsBase.pathname = "/ws";
        socket = new WebSocket(`${wsBase.toString()}?ticket=${encodeURIComponent(ticket)}`);
        socket.onopen = () => {
          setStatus("обновляется в реальном времени");
          delay = 1000;
          void refresh();
          if (pingTimer) clearInterval(pingTimer);
          pingTimer = setInterval(() => {
            if (socket?.readyState === WebSocket.OPEN) socket.send('{"type":"ping"}');
          }, 25000);
        };
        socket.onmessage = (event) => {
          try {
            const message = JSON.parse(event.data) as { type?: string; courseId?: string; likes?: number; enrolled?: number };
            if (message.courseId !== courseId) return;
            if (message.type === "course.liked" && typeof message.likes === "number") setLikes(message.likes);
            if ((message.type === "enrollment.created" || message.type === "enrollment.deleted") && typeof message.enrolled === "number") setEnrolled(message.enrolled);
            if (message.type === "course.updated") void refresh();
          } catch { /* Ignore malformed events from a closed or incompatible socket. */ }
        };
        socket.onclose = () => {
          if (pingTimer) clearInterval(pingTimer);
          if (!stopped) {
            setStatus("Переподключаемся…");
            void refresh();
            reconnectTimer = setTimeout(() => void connect(), delay);
            delay = Math.min(delay * 2, 30000);
          }
        };
        socket.onerror = () => socket?.close();
      } catch {
        if (!stopped) {
          setStatus("Live-связь временно недоступна; обновляем данные через API");
          void refresh();
          reconnectTimer = setTimeout(() => void connect(), delay);
          delay = Math.min(delay * 2, 30000);
        }
      }
    }

    void connect();
    return () => {
      stopped = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pingTimer) clearInterval(pingTimer);
      socket?.close();
    };
  }, [courseId]);

  return <p className="max-w-56 text-right text-xs text-zinc-500" aria-live="polite">❤ {likes} · Записаны: {enrolled} · {status}</p>;
}
