import Link from "next/link";
import { gql } from "@/lib/graphql";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { EnrollForm } from "@/components/EnrollForm";
import { API_URL } from "@/lib/api";
import { CertificateCard, type Certificate } from "@/components/CertificateCard";

const MY_COURSES = `
  query MyCourses($id: ID!) {
    student(id: $id) {
      name
      enrollments {
        id enrolledAt
        course { id title credits level }
        progress { completedLessonIds completedLessons totalLessons percent nextLessonId }
      }
    }
  }
`;

type MyCourses = {
  student: {
    name: string;
    enrollments: {
      id: string;
      enrolledAt: string;
      course: { id: string; title: string; credits: number; level: string };
      progress: { completedLessonIds: string[]; completedLessons: number; totalLessons: number; percent: number; nextLessonId: string | null };
    }[];
  } | null;
};

export default async function MyCoursesPage() {
  const user = await verifySession("/my-courses");
  if (user.student_id === null) return <main className="mx-auto max-w-3xl rounded-xl border bg-white p-6"><h1 className="text-2xl font-bold">Учебный план</h1><p className="mt-3 text-zinc-600">У администратора нет личного плана обучения.</p></main>;
  const token = await readToken();
  const { student } = await gql<MyCourses>(MY_COURSES, { id: String(user.student_id) }, token);
  if (student === null) throw new Error("Student not found");
  const certificateResponse = await fetch(`${API_URL}/certificates/me`, {
    headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
  });
  if (!certificateResponse.ok) throw new Error("Не удалось загрузить сертификаты.");
  const certificates = await certificateResponse.json() as Certificate[];
  const certificateByCourse = new Map(certificates.map((certificate) => [certificate.courseId, certificate]));

  return <main className="mx-auto max-w-3xl space-y-5">
    <div><p className="text-sm font-semibold uppercase tracking-wide text-red-700">Личный кабинет</p><h1 className="mt-1 text-3xl font-bold">Мои курсы</h1><p className="mt-2 text-zinc-600">План обучения: {student.name}</p></div>
    {student.enrollments.length === 0 ? <section className="rounded-xl border bg-white p-6">
      <h2 className="text-lg font-bold">Здесь появятся ваши курсы</h2><p className="mt-2 text-zinc-600">Выберите курс в каталоге, чтобы записаться и начать обучение.</p><Link href="/courses" className="mt-4 inline-block rounded-lg bg-red-600 px-4 py-2 font-semibold text-white">Открыть каталог</Link>
    </section> : <ul className="space-y-4">
      {student.enrollments.map(({ id, enrolledAt, course, progress }) => <li key={id} className="rounded-xl border bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><Link href={`/courses/${encodeURIComponent(course.id)}`} className="text-lg font-bold text-red-800 underline">{course.title}</Link><p className="mt-1 text-sm text-zinc-600">{course.credits} кредитов · {course.level} · записаны {new Date(enrolledAt).toLocaleDateString("ru-RU")}</p></div>
          <Link href={`/courses/${encodeURIComponent(course.id)}`} className="text-sm font-semibold text-red-700 underline">Страница курса</Link>
        </div>
        <div className="mt-4">
          <div className="flex justify-between text-sm"><span>Прогресс: {progress.completedLessons} из {progress.totalLessons} уроков</span><strong>{progress.percent}%</strong></div>
          <progress className="mt-2 h-3 w-full accent-green-600" aria-label={`Прогресс курса ${course.title}`} max={100} value={progress.percent}>{progress.percent}%</progress>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          {progress.nextLessonId ? <Link href={`/courses/${encodeURIComponent(course.id)}/lessons/${progress.nextLessonId}`} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white">Продолжить обучение</Link> : progress.totalLessons > 0 ? <span className="font-semibold text-green-800">Курс пройден</span> : <span className="text-sm text-zinc-600">Видео ещё добавляются</span>}
          <EnrollForm courseId={course.id} enrollmentId={Number(id)} />
        </div>
        {certificateByCourse.has(course.id) && <div className="mt-4">
          <CertificateCard certificate={certificateByCourse.get(course.id)!} />
        </div>}
      </li>)}
    </ul>}
  </main>;
}
