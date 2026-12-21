import { getCourses } from "@/lib/courses";
import { CourseBrowser } from "@/components/CourseBrowser";

export default async function CoursesPage() {
  const courses = await getCourses();

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <span className="inline-block text-xs uppercase tracking-widest font-bold text-red-800 bg-red-50 border border-red-200 px-3 py-1 rounded-full">
          Available courses
        </span>
        <h1 className="text-4xl font-extrabold tracking-tight text-zinc-900">
          Course Catalog
        </h1>
        <p className="text-zinc-600">
          Учебные программы с видеоуроками, прогрессом и рекомендациями.
        </p>
      </div>

      <CourseBrowser initial={courses} />
    </div>
  );
}
