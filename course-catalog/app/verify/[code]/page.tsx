import Link from "next/link";
import { API_URL } from "@/lib/api";
import { CertificateLookupForm } from "@/components/CertificateLookupForm";
import type { Certificate } from "@/components/CertificateCard";

type Verification = Certificate & { valid: boolean };

export default async function VerifyCertificateCodePage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  const response = await fetch(`${API_URL}/certificates/${encodeURIComponent(code)}`, { cache: "no-store" });
  const certificate = response.ok ? await response.json() as Verification : null;
  if (!response.ok && response.status !== 404) throw new Error("Проверка временно недоступна.");

  return <main className="mx-auto max-w-2xl space-y-5">
    <section className={`rounded-2xl border p-6 shadow-sm sm:p-8 ${certificate?.valid ? "border-emerald-300 bg-emerald-50" : "border-red-200 bg-white"}`}>
      <p className="text-sm font-semibold uppercase tracking-wide">Проверка документа</p>
      <h1 className="mt-2 text-3xl font-bold">{certificate?.valid ? "Сертификат подтверждён" : "Сертификат не найден"}</h1>
      {certificate?.valid ? <>
        <p className="mt-3 text-emerald-900">Этот код соответствует записи о завершении курса в каталоге WEB_Final.</p>
        <dl className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-emerald-200 bg-white p-4"><dt className="text-sm text-zinc-500">Выпускник</dt><dd className="mt-1 font-semibold">{certificate.studentName}</dd></div>
          <div className="rounded-xl border border-emerald-200 bg-white p-4"><dt className="text-sm text-zinc-500">Курс</dt><dd className="mt-1 font-semibold">{certificate.courseTitle}</dd></div>
          <div className="rounded-xl border border-emerald-200 bg-white p-4"><dt className="text-sm text-zinc-500">Завершено уроков</dt><dd className="mt-1 font-semibold">{certificate.completedLessons} из {certificate.totalLessons}</dd></div>
          <div className="rounded-xl border border-emerald-200 bg-white p-4"><dt className="text-sm text-zinc-500">Дата выдачи</dt><dd className="mt-1 font-semibold">{certificate.issuedAt.slice(0, 10)}</dd></div>
        </dl>
        <p className="mt-5 break-all font-mono text-sm">Код: {certificate.code}</p>
      </> : <p className="mt-3 text-zinc-600">Код неверный или сертификат больше не действителен. Проверьте символы и попробуйте снова.</p>}
    </section>
    {!certificate?.valid && <section className="rounded-2xl border bg-white p-5">
      <h2 className="font-bold">Проверить другой код</h2>
      <CertificateLookupForm />
    </section>}
    <Link href="/courses" className="inline-block text-sm font-semibold text-red-700 underline">Открыть каталог курсов</Link>
  </main>;
}
