import { verifySession } from "@/lib/dal";
import { getCourses } from "@/lib/courses";
import { AssistantPanel } from "@/components/AssistantPanel";

export default async function AssistantPage() {
  await verifySession("/assistant");
  const courses = await getCourses();
  const catalog = courses.map(({ id, title, description, level }) => ({ id, title, description, level }));
  return (
    <section className="mx-auto max-w-3xl space-y-5">
      <header className="space-y-2">
        <h1 className="text-3xl font-black">AI-советник</h1>
        <p className="text-zinc-600">Начните с двух базовых курсов или подберите варианты по своим интересам.</p>
      </header>
      <AssistantPanel catalog={catalog} />
    </section>
  );
}
