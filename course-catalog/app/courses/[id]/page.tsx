import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { getCourse } from "@/lib/courses";
import { EnrollForm } from "@/components/EnrollForm";
import LikeButton from "@/components/LikeButton";
import { API_URL } from "@/lib/api";
import { CourseLiveCounters } from "@/components/CourseLiveCounters";
import { FavoriteButton } from "@/components/FavoriteButton";
import { readToken } from "@/lib/session";
import { CertificateCard, type Certificate } from "@/components/CertificateCard";
import { CourseReviews } from "@/components/CourseReviews";

type Lesson = { id: number; position: number; title: string; durationSeconds: number; isPreview: boolean };
type Progress = { completedLessonIds: number[]; completedLessons: number; totalLessons: number; percent: number; nextLessonId: number | null; certificate: Certificate | null };
type Similar = { courseId: string; title: string; score: number };

export default async function CoursePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const course = await getCourse(id);
  if (!course) notFound();

  const token = await readToken();
  const headers = token ? { Authorization: `Bearer ${token}` } : undefined;
  const [lessonsResponse, similarResponse] = await Promise.all([
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}/lessons`, { headers, cache: "no-store" }),
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}/similar?limit=4`, { cache: "no-store" }),
  ]);
  if (!lessonsResponse.ok || !similarResponse.ok) throw new Error("Не удалось загрузить уроки курса и рекомендации.");
  const lessons = await lessonsResponse.json() as Lesson[];
  const similar = await similarResponse.json() as Similar[];

  let role: string | null = null;
  let enrollmentId: number | null = null;
  let progress: Progress | null = null;
  if (token) {
    const meResponse = await fetch(`${API_URL}/me`, { headers, cache: "no-store" });
    if (meResponse.status === 401) redirect(`/login?expired=1&next=${encodeURIComponent(`/courses/${id}`)}`);
    if (!meResponse.ok) throw new Error("Не удалось проверить учётную запись.");
    const user = await meResponse.json() as { role: string; student_id: number | null };
    role = user.role;
    if (user.role === "student" && user.student_id !== null) {
      const enrollmentResponse = await fetch(`${API_URL}/students/${user.student_id}/enrollments`, { headers, cache: "no-store" });
      if (!enrollmentResponse.ok) throw new Error("Не удалось загрузить записи на курсы.");
      const enrollments = await enrollmentResponse.json() as Array<{ id: number; courseId: string }>;
      enrollmentId = enrollments.find((item) => item.courseId === id)?.id ?? null;
      if (enrollmentId !== null) {
        const progressResponse = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/progress`, { headers, cache: "no-store" });
        if (!progressResponse.ok) throw new Error("Не удалось загрузить прогресс курса.");
        progress = await progressResponse.json() as Progress;
      }
    }
  }

  const completed = new Set(progress?.completedLessonIds ?? []);
  const canViewAll = role === "admin" || enrollmentId !== null;
  const canEnroll = role !== "admin";
  const totalMinutes = Math.ceil(course.durationSeconds / 60);

  return <main className="mx-auto max-w-4xl space-y-6 py-4">
    <Link href="/courses" className="text-sm font-semibold text-red-700 underline">← Все курсы</Link>
    <article className="rounded-3xl border border-red-100 bg-white p-6 shadow-xl shadow-red-500/5 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl space-y-3">
          <p className="text-sm font-semibold uppercase tracking-wide text-red-700">{course.level} · {course.isElective ? "Факультатив" : "Основной курс"}</p>
          <h1 className="text-3xl font-black tracking-tight text-zinc-900">{course.title}</h1>
          <p className="leading-relaxed text-zinc-600">{course.description}</p>
          <p className="text-sm text-zinc-600">{course.lessonsCount} видеоуроков · {totalMinutes} мин. · {course.credits} кредитов</p>
          <p className="text-sm font-semibold text-amber-700">★ {course.ratingAverage.toFixed(1)} из 5 · {course.ratingCount} отзывов</p>
          {course.tags.length > 0 && <ul aria-label="Темы курса" className="flex flex-wrap gap-2">{course.tags.map((tag) => <li key={tag} className="rounded-full border border-red-100 bg-red-50 px-3 py-1 text-xs font-semibold text-red-800">{tag}</li>)}</ul>}
        </div>
        <div className="flex flex-col items-end gap-2">
          {role !== "admin" && <LikeButton courseId={course.id} initialLikes={course.likes} signedIn={role === "student"} />}
          <FavoriteButton courseId={course.id} />
          <CourseLiveCounters courseId={course.id} likes={course.likes} enrolled={course.enrolledCount} />
        </div>
      </div>
    </article>

    {progress && <section aria-label="Прогресс обучения" className="rounded-xl border border-green-200 bg-green-50 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-bold">Ваш прогресс</h2><span>{progress.completedLessons} из {progress.totalLessons} уроков · {progress.percent}%</span></div>
      <progress className="mt-3 h-3 w-full accent-green-600" aria-label="Прогресс курса" max={100} value={progress.percent}>{progress.percent}%</progress>
      {progress.nextLessonId !== null && <Link href={`/courses/${id}/lessons/${progress.nextLessonId}`} className="mt-3 inline-block font-semibold text-green-900 underline">Продолжить обучение →</Link>}
      {progress.certificate && <div className="mt-4"><CertificateCard certificate={progress.certificate} /></div>}
    </section>}

    {canEnroll && <section className="rounded-xl border bg-white p-5">
      <h2 className="text-xl font-bold">Запись на курс</h2>
      <EnrollForm courseId={course.id} enrollmentId={enrollmentId} />
    </section>}

    <section className="rounded-xl border bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="text-xl font-bold">Уроки курса</h2>
        <span className="text-sm text-zinc-500">{lessons.length} видеоуроков · {totalMinutes} мин.</span>
      </div>
      {lessons.length ? <ol className="mt-4 divide-y">
        {lessons.map((lesson) => {
          const accessible = canViewAll || lesson.isPreview;
          const isCompleted = completed.has(lesson.id);
          return <li key={lesson.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div className="min-w-0">
              <p className="font-semibold">{lesson.position}. {lesson.title}</p>
              <p className="mt-1 text-sm text-zinc-500">{Math.ceil(lesson.durationSeconds / 60)} мин. {lesson.isPreview && "· Превью"} {isCompleted && "· Пройдено"} {!accessible && "· Закрыто до записи"}</p>
            </div>
            {accessible ? <Link href={`/courses/${id}/lessons/${lesson.id}`} className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-800 underline">{isCompleted ? "Повторить" : "Открыть урок"}</Link> : <span aria-label="Доступно после записи" className="rounded-lg bg-zinc-100 px-3 py-2 text-sm text-zinc-600">🔒 Запишитесь</span>}
          </li>;
        })}
      </ol> : <p className="mt-3 text-zinc-600">Для этого курса пока не добавлены видеоуроки.</p>}
    </section>

    <CourseReviews courseId={course.id} canReview={role === "student" && enrollmentId !== null} />

    <section className="space-y-3">
      <h2 className="text-xl font-bold">Похожие курсы</h2>
      {similar.length ? <ul className="grid gap-3 sm:grid-cols-2">{similar.map((item) => <li key={item.courseId} className="rounded-xl border bg-white p-4"><Link href={`/courses/${encodeURIComponent(item.courseId)}`} className="font-semibold text-red-800 underline">{item.title}</Link><p className="mt-1 text-xs text-zinc-500">Смысловое совпадение: {Math.round(item.score * 100)}%</p></li>)}</ul> : <p className="rounded-xl border bg-white p-4 text-sm text-zinc-600">Похожие курсы не найдены.</p>}
    </section>
  </main>;
}
