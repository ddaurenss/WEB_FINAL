import Link from "next/link";
import { getCourses } from "@/lib/courses";
export default async function HomePage() {
  const courses = await getCourses();
  return <div className="space-y-16 pb-12">
    <section className="overflow-hidden rounded-3xl home-hero border px-6 py-14 shadow-xl shadow-red-500/5 sm:px-12 lg:px-16">
      <p className="text-sm font-bold uppercase tracking-[.2em] home-hero-eyebrow">Учись в удобном темпе</p>
      <h1 className="mt-4 max-w-3xl text-4xl font-black leading-tight tracking-tight home-hero-title sm:text-6xl">Новые навыки начинаются с хорошего курса</h1>
      <p className="mt-5 max-w-2xl text-lg leading-8 home-hero-description">Практические курсы, видеоуроки и наглядный прогресс обучения — в одном месте.</p>
      <div className="mt-8 flex flex-wrap gap-3"><Link href="/courses" className="rounded-xl bg-red-600 px-6 py-3 font-bold text-white shadow-lg shadow-red-600/20 hover:bg-red-700">Открыть каталог</Link><Link href="/register" className="rounded-xl border border-zinc-200 bg-white px-6 py-3 font-bold text-zinc-800 hover:border-red-300">Создать аккаунт</Link></div>
    </section>
    <section><div className="mb-6 flex items-end justify-between gap-4"><div><p className="text-sm font-bold uppercase tracking-widest text-red-700">Выбор каталога</p><h2 className="mt-2 text-3xl font-black">Популярные курсы</h2></div><Link href="/courses" className="font-semibold text-red-700 underline">Все курсы</Link></div>
      {courses.length === 0 && <p className="rounded-xl border p-5">В каталоге пока нет курсов. Загляните позже.</p>}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{courses.slice(0, 6).map((course) => <article key={course.id} className="rounded-2xl border bg-white p-5 shadow-sm transition hover:-translate-y-1 hover:shadow-md"><div className="mb-4 flex h-28 items-end rounded-xl course-art p-4"><span className="text-4xl font-black text-red-600">{course.title.slice(0,1)}</span></div><h3 className="text-lg font-bold">{course.title}</h3><p className="mt-2 line-clamp-3 text-sm leading-6 text-zinc-600">{course.description}</p><div className="mt-5 flex items-center justify-between"><span className="text-sm text-zinc-500">{course.credits} кредитов · ❤ {course.likes}</span><Link href={`/courses/${encodeURIComponent(course.id)}`} className="font-semibold text-red-700 underline">Подробнее</Link></div></article>)}</div>
    </section>
  </div>;
}
