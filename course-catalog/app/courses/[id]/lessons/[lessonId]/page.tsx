import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { readToken } from "@/lib/session";
import { ProgressToggle } from "./progress-toggle";
import { EnrollForm } from "@/components/EnrollForm";
import { CertificateCard, type Certificate } from "@/components/CertificateCard";
import VideoPlayer from "@/components/VideoPlayer";
import { LessonAssistant } from "@/components/LessonAssistant";

type Lesson = { id: number; courseId: string; position: number; title: string; description: string; durationSeconds: number; isPreview: boolean; hasVideo: boolean; hasPoster?: boolean };
type CourseLesson = { id: number; position: number; title: string; isPreview: boolean; durationSeconds: number; hasVideo?: boolean };
type Course = { id: string; title: string };
type CourseProgress = {
  completedLessonIds: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  certificate: Certificate | null;
};

export default async function LessonPage({ params }: { params: Promise<{ id: string; lessonId: string }> }) {
  const { id, lessonId } = await params;
  const token = await readToken();
  const nextPath = `/courses/${encodeURIComponent(id)}/lessons/${encodeURIComponent(lessonId)}`;
  if (!token) redirect(`/login?next=${encodeURIComponent(nextPath)}`);
  const headers = { Authorization: `Bearer ${token}` };
  const [lessonResponse, courseLessonsResponse, meResponse, courseResponse] = await Promise.all([
    fetch(`${API_URL}/lessons/${encodeURIComponent(lessonId)}`, { headers, cache: "no-store" }),
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}/lessons`, { headers, cache: "no-store" }),
    fetch(`${API_URL}/me`, { headers, cache: "no-store" }),
    fetch(`${API_URL}/courses/${encodeURIComponent(id)}`, { cache: "no-store" }),
  ]);
  if (lessonResponse.status === 404 || courseResponse.status === 404) notFound();
  if (lessonResponse.status === 401 || meResponse.status === 401) redirect(`/login?expired=1&next=${encodeURIComponent(nextPath)}`);
  if (!courseLessonsResponse.ok || !meResponse.ok || !courseResponse.ok) throw new Error("Не удалось загрузить материалы урока.");
  const courseLessons = await courseLessonsResponse.json() as CourseLesson[];
  const course = await courseResponse.json() as Course;
  const user = await meResponse.json() as { role: string; student_id: number | null };
  if (lessonResponse.status === 403) return <section className="mx-auto max-w-2xl rounded-2xl border bg-white p-6 shadow-sm">
    <h1 className="text-2xl font-bold">Нужна запись на курс</h1>
    <p className="mt-3 text-zinc-600">Запишитесь, чтобы открыть уроки и сохранять прогресс. Превью доступно после входа.</p>
    <EnrollForm courseId={id} />
    <Link className="mt-4 inline-block text-red-700 underline" href={`/courses/${encodeURIComponent(id)}`}>Вернуться к курсу</Link>
  </section>;
  if (!lessonResponse.ok) throw new Error(`Не удалось загрузить урок (${lessonResponse.status}).`);
  const lesson = await lessonResponse.json() as Lesson;
  if (lesson.courseId !== id) notFound();

  const ordered = [...courseLessons].sort((a, b) => a.position - b.position);
  const index = ordered.findIndex((item) => item.id === lesson.id);
  if (index < 0) notFound();
  const previous = index > 0 ? ordered[index - 1] : null;
  const next = index < ordered.length - 1 ? ordered[index + 1] : null;
  const videoLessons = ordered.filter((item) => item.hasVideo !== false);
  let progress: CourseProgress = {
    completedLessonIds: [], completedLessons: 0, totalLessons: videoLessons.length, percent: 0, certificate: null,
  };
  let enrolled = false;
  if (user.role === "student" && user.student_id !== null) {
    const progressResponse = await fetch(`${API_URL}/courses/${encodeURIComponent(id)}/progress`, { headers, cache: "no-store" });
    if (progressResponse.ok) {
      const data = await progressResponse.json() as CourseProgress;
      if (data.totalLessons > 0) {
        progress = data;
        enrolled = true;
      }
    } else if (progressResponse.status !== 403) throw new Error("Не удалось загрузить прогресс урока.");
  }
  const completedIds = new Set(progress.completedLessonIds);
  const progressTotal = user.role === "student" && enrolled ? progress.totalLessons : videoLessons.length;
  const completedCount = user.role === "student" && enrolled ? progress.completedLessons : 0;
  const remainingCount = Math.max(0, progressTotal - completedCount);
  const percent = progressTotal > 0 ? Math.round(completedCount * 100 / progressTotal) : 0;
  let savedPosition = 0;
  if (user.role === "student" && enrolled && lesson.hasVideo) {
    const positionResponse = await fetch(`${API_URL}/lessons/${encodeURIComponent(lessonId)}/position`, { headers, cache: "no-store" });
    if (positionResponse.ok) {
      const position = await positionResponse.json() as { positionSeconds?: number };
      savedPosition = Number.isFinite(position.positionSeconds) ? Math.max(0, Number(position.positionSeconds)) : 0;
    } else if (positionResponse.status !== 403 && positionResponse.status !== 404) {
      throw new Error("Не удалось загрузить место остановки видео.");
    }
  }

  return <main className="mx-auto max-w-screen-2xl space-y-4">
    <Link className="inline-flex text-sm font-semibold text-red-700 underline" href={`/courses/${encodeURIComponent(id)}`}>← К странице курса</Link>
    <div className="grid gap-5 md:grid-cols-[minmax(260px,340px)_minmax(0,1fr)] md:items-start">
      <aside className="space-y-4 md:sticky md:top-4 md:max-h-[calc(100vh-2rem)] md:overflow-y-auto md:pr-1" aria-label="Программа обучения">
        <section className="rounded-2xl border bg-white p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-red-700">Программа курса</p>
          <h1 className="mt-2 text-xl font-bold leading-snug">{course.title}</h1>
          <p className="mt-3 text-sm text-zinc-600">Урок {index + 1} из {ordered.length}</p>
          <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-zinc-100" role="progressbar" aria-label="Прогресс курса" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
            <div className="h-full rounded-full bg-emerald-600 transition-all" style={{ width: `${percent}%` }} />
          </div>
          <p className="mt-2 text-sm font-semibold">Пройдено {completedCount} из {progressTotal} уроков · {percent}%</p>
          <p className="mt-1 text-sm text-zinc-600">Осталось пройти: {remainingCount}</p>
          {user.role === "student" && !enrolled && <p className="mt-2 text-xs text-zinc-500">Запишитесь на курс, чтобы сохранять отметки о прохождении.</p>}
        </section>

        <nav aria-label="Уроки курса" className="overflow-hidden rounded-2xl border bg-white shadow-sm">
          <h2 className="border-b px-5 py-4 text-sm font-bold">Содержание курса</h2>
          <ol className="divide-y">
            {ordered.map((item, itemIndex) => {
              const active = item.id === lesson.id;
              const completed = completedIds.has(item.id);
              const draft = item.hasVideo === false;
              return <li key={item.id}>
                <Link
                  href={`/courses/${encodeURIComponent(id)}/lessons/${item.id}`}
                  aria-current={active ? "page" : undefined}
                  className={`flex gap-3 px-4 py-3 transition-colors hover:bg-zinc-50 ${active ? "border-l-4 border-red-600 bg-red-50" : "border-l-4 border-transparent"}`}
                >
                  <span className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${completed ? "bg-emerald-600 text-white" : active ? "bg-red-600 text-white" : "bg-zinc-100 text-zinc-700"}`} aria-label={completed ? "Пройдено" : active ? "Текущий урок" : undefined}>
                    {completed ? "✓" : itemIndex + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold leading-snug">{item.title}</span>
                    <span className="mt-1 block text-xs text-zinc-500">{Math.ceil(item.durationSeconds / 60)} мин.{item.isPreview ? " · Превью" : ""}{draft ? " · Видео не загружено" : ""}</span>
                  </span>
                  {active && <span className="mt-1 text-xs font-semibold text-red-700">Сейчас</span>}
                </Link>
              </li>;
            })}
          </ol>
        </nav>

        {user.role === "student" && progress.certificate && <CertificateCard certificate={progress.certificate} />}
      </aside>

      <section className="min-w-0 space-y-5 rounded-2xl border bg-white p-4 shadow-sm sm:p-6">
        <div>
          <p className="text-sm font-semibold text-zinc-500">Урок {index + 1} · {Math.ceil(lesson.durationSeconds / 60)} мин.</p>
          <h2 className="mt-1 text-2xl font-bold sm:text-3xl">{lesson.title}</h2>
          <p className="mt-3 max-w-3xl leading-relaxed text-zinc-600">{lesson.description}</p>
        </div>
        {lesson.hasVideo ? <VideoPlayer lessonId={lessonId} title={lesson.title} resumeAt={savedPosition} canSavePosition={user.role === "student" && enrolled} poster={lesson.hasPoster ? `/api/lessons/${encodeURIComponent(lessonId)}/poster` : null} /> : <div className="rounded-xl border border-amber-200 bg-amber-50 p-5"><h3 className="font-bold">Видео ещё не загружено</h3><p className="mt-1 text-sm text-amber-900">Администратор может добавить ролик в редакторе уроков.</p></div>}
        {lesson.hasVideo && (user.role === "admin" || enrolled) && <LessonAssistant lessonId={lessonId} />}
        {user.role === "student" && enrolled && lesson.hasVideo && <ProgressToggle
          lessonId={Number(lessonId)}
          initialCompleted={completedIds.has(lesson.id)}
          initialCertificate={progress.certificate}
        />}
        <nav aria-label="Предыдущий и следующий урок" className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          {previous ? <Link href={`/courses/${encodeURIComponent(id)}/lessons/${previous.id}`} className="max-w-full text-sm font-semibold text-red-700 underline">← Предыдущий: {previous.title}</Link> : <span />}
          {next ? <Link href={`/courses/${encodeURIComponent(id)}/lessons/${next.id}`} className="max-w-full text-sm font-semibold text-red-700 underline">Следующий: {next.title} →</Link> : <Link href={`/courses/${encodeURIComponent(id)}`} className="text-sm font-semibold text-red-700 underline">К странице курса →</Link>}
        </nav>
      </section>
    </div>
  </main>;
}
