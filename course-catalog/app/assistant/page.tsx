import { verifySession } from "@/lib/dal";
import { AssistantPanel } from "@/components/AssistantPanel";
export default async function AssistantPage() {
  await verifySession("/assistant");
  return <section className="mx-auto max-w-3xl space-y-5"><h1 className="text-3xl font-black">AI-советник</h1><p className="text-zinc-600">Опишите интересы, найдите курс или задайте вопрос по каталогу. В локальной сборке работает детерминированный mock.</p><AssistantPanel /></section>;
}
