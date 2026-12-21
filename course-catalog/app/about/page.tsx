export default function AboutPage() {
  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">
        О проекте
      </h1>
      <p className="text-slate-600 leading-relaxed">
        Каталог учебных курсов разработан в рамках дисциплины «Advanced Web Technologies».
      </p>
      <p className="text-slate-600 leading-relaxed">
        Проект объединяет Next.js, FastAPI и PostgreSQL. В нём доступны видеоуроки, отслеживание прогресса и сертификаты.
      </p>
    </div>
  );
}
