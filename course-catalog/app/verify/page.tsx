import Link from "next/link";
import { redirect } from "next/navigation";
import { CertificateLookupForm } from "@/components/CertificateLookupForm";

export default async function VerifyCertificatePage({ searchParams }: { searchParams: Promise<{ code?: string | string[] }> }) {
  const params = await searchParams;
  const queryCode = Array.isArray(params.code) ? params.code[0] : params.code;
  if (queryCode?.trim()) redirect(`/verify/${encodeURIComponent(queryCode.trim().toUpperCase())}`);

  return <main className="mx-auto max-w-xl rounded-2xl border bg-white p-6 shadow-sm sm:p-8">
    <p className="text-sm font-semibold uppercase tracking-wide text-red-700">Публичная проверка</p>
    <h1 className="mt-2 text-3xl font-bold">Проверить сертификат</h1>
    <p className="mt-3 text-zinc-600">Введите код с сертификата. Ссылка проверки имеет вид <span className="font-mono text-sm">/verify/WEB-…</span>.</p>
    <CertificateLookupForm />
    <Link href="/courses" className="mt-6 inline-block text-sm font-semibold text-red-700 underline">Вернуться в каталог</Link>
  </main>;
}
