"use client";
import { useEffect, useState } from "react";
export function CourseLiveCounters({ courseId, likes: initialLikes, enrolled: initialEnrolled }: { courseId: string; likes: number; enrolled: number }) {
  const [likes, setLikes] = useState(initialLikes); const [enrolled, setEnrolled] = useState(initialEnrolled); const [status, setStatus] = useState("offline");
  useEffect(() => {
    let socket: WebSocket | undefined; let stopped = false; let timer: ReturnType<typeof setTimeout>; let delay = 1000;
    async function connect() {
      if (stopped) return;
      try {
        const ticketResponse = await fetch("/api/ws/ticket", { method: "POST" });
        if (ticketResponse.status === 401) { setStatus("войдите для live обновлений"); return; }
        if (!ticketResponse.ok) throw new Error();
        const { ticket } = await ticketResponse.json() as { ticket: string };
        const wsBase = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
        socket = new WebSocket(`${wsBase}?ticket=${encodeURIComponent(ticket)}`);
        socket.onopen = () => { setStatus("онлайн"); delay = 1000; void fetch(`/api/courses/${encodeURIComponent(courseId)}/live`).then((r) => r.json()).then((data: { likes: number; enrolled: number }) => { setLikes(data.likes); setEnrolled(data.enrolled); }).catch(() => undefined); };
        socket.onmessage = (event) => { try { const message = JSON.parse(event.data); if (message.courseId !== courseId) return; if (message.type === "course.liked") setLikes(message.likes); if (message.type === "enrollment.created" || message.type === "enrollment.deleted") setEnrolled(message.enrolled); } catch { /* ignore invalid event */ } };
        socket.onclose = () => { if (!stopped) { setStatus("переподключение…"); timer = setTimeout(connect, delay); delay = Math.min(delay * 2, 30000); } };
        socket.onerror = () => socket?.close();
      } catch { if (!stopped) { setStatus("переподключение…"); timer = setTimeout(connect, delay); delay = Math.min(delay * 2, 30000); } }
    }
    void connect();
    return () => { stopped = true; clearTimeout(timer); socket?.close(); };
  }, [courseId]);
  return <p className="text-sm text-zinc-500" aria-live="polite">❤ {likes} · Записаны: {enrolled} · {status}</p>;
}
