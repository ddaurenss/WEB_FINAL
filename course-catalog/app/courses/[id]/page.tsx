import Link from "next/link";
import { notFound } from "next/navigation";
import { getCourse } from "@/lib/courses";
import { EnrollForm } from "@/components/EnrollForm";
import LikeButton from "@/components/LikeButton";
import { API_URL } from "@/lib/api";
import { CourseLiveCounters } from "@/components/CourseLiveCounters";
import { FavoriteButton } from "@/components/FavoriteButton";

type CoursePageProps = {
  params: Promise<{ id: string }>;
};

export default async function CoursePage({ params }: CoursePageProps) {
  const { id } = await params;
  const course = await getCourse(id);
  const lessonResponse = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/lessons`, { cache: "no-store" });
  const lessons = lessonResponse.ok ? await lessonResponse.json() as Array<{ id: number; position: number; title: string; durationSeconds: number; isPreview: boolean }> : [];
  const liveResponse = await fetch(`${API_URL}/stats/courses`, { cache: "no-store" });
  const stats = liveResponse.ok ? await liveResponse.json() as Array<{ course_id: string; enrolled: number }> : [];

  if (!course) {
    notFound();
  }

  return (
    <div className="max-w-2xl mx-auto py-6">
      <div className="mb-4">
        <Link
          href="/courses"
          className="text-xs font-semibold text-zinc-500 hover:text-red-600 transition-colors"
        >
          ← Back to courses
        </Link>
      </div>

      <article className="rounded-3xl border border-red-100 bg-white p-6 sm:p-8 shadow-xl shadow-red-500/5 flex flex-col sm:flex-row items-center sm:items-start gap-8">
        {/* Контент справа: заголовок, описание, цена и лайк */}
        <div className="flex flex-col justify-between flex-1 text-center sm:text-left min-h-[230px] w-full">
          <div className="space-y-3">
            <h1 className="text-2xl sm:text-3xl font-black text-zinc-900 tracking-tight">
              {course.title}
            </h1>
            <p className="text-zinc-600 text-sm leading-relaxed">
              {course.description}
            </p>
          </div>

          <div className="pt-6 mt-auto border-t border-zinc-100 flex items-center justify-between">
            <span className="text-xl font-black text-zinc-900">
              {course.credits} credits
            </span>
            <div className="space-y-2 text-right"><LikeButton courseId={course.id} initialLikes={course.likes} /><FavoriteButton courseId={course.id} /><CourseLiveCounters courseId={course.id} likes={course.likes} enrolled={stats.find((item) => item.course_id === course.id)?.enrolled ?? 0} /></div>
          </div>
        </div>
      </article>
      <section className="mt-8 rounded-xl border bg-white p-6 space-y-4">
        <h2 className="text-xl font-bold">Enroll in this course</h2>
        <EnrollForm courseId={course.id} />
      </section>
      <section className="mt-8 rounded-xl border bg-white p-6">
        <h2 className="text-xl font-bold">Уроки курса</h2>
        {lessons.length ? <ol className="mt-4 divide-y">{lessons.map((lesson) => <li key={lesson.id} className="flex items-center justify-between gap-4 py-3"><span><strong>{lesson.position}. {lesson.title}</strong>{lesson.isPreview && <span className="ml-2 rounded bg-green-50 px-2 py-1 text-xs text-green-800">Превью</span>}<span className="ml-2 text-sm text-zinc-500">{Math.ceil(lesson.durationSeconds / 60)} мин.</span></span><Link href={`/courses/${id}/lessons/${lesson.id}`} className="text-sm font-semibold text-red-700 underline">Открыть</Link></li>)}</ol> : <p className="mt-3 text-sm text-zinc-500">Уроки пока не добавлены.</p>}
      </section>
    </div>
  );
}
