"use client";

import { useState } from "react";
import type { Course } from "@/lib/courses";

export default function LikeButton({ courseId, initialLikes }: { courseId: string; initialLikes: number }) {
  const [likes, setLikes] = useState(initialLikes);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  async function handleClick() {
    // 10 like button that sends a POST request to the server to increment the like count for a course. The button is disabled while the request is pending, and an error message is displayed if the request fails.
    setPending(true);
    setFailed(false);
    try {
      const res = await fetch(`/api/courses/${encodeURIComponent(courseId)}/like`, { method: "POST" });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const course: Course = await res.json();
      setLikes(course.likes);
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  return <div>
    <button onClick={handleClick} disabled={pending} className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-red-600 disabled:opacity-50" aria-label={`Like course: ${likes} likes`}>❤ {likes}</button>
    {failed && <p role="alert" className="text-red-600">Failed to like the course</p>}
  </div>;
}
