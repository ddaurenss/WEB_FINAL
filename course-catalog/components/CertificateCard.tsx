import Link from "next/link";

export type Certificate = {
  code: string;
  studentName: string;
  courseId: string;
  courseTitle: string;
  completedLessons: number;
  totalLessons: number;
  issuedAt: string;
  revokedAt?: string | null;
  valid?: boolean;
};

export function CertificateCard({ certificate }: { certificate: Certificate }) {
  return <section aria-label="Сертификат о прохождении курса" className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-emerald-950">
    <p className="text-xs font-bold uppercase tracking-wide text-emerald-800">Курс завершён</p>
    <h2 className="mt-1 font-bold">Сертификат готов</h2>
    <p className="mt-2 text-sm">Код подтверждения</p>
    <p className="mt-1 break-all rounded-md bg-white/80 px-2 py-1 font-mono text-sm font-semibold">{certificate.code}</p>
    <p className="mt-2 text-xs text-emerald-900">Выдан {certificate.issuedAt.slice(0, 10)}</p>
    <Link href={`/certificates/${encodeURIComponent(certificate.code)}`} className="mt-3 inline-flex font-semibold text-emerald-900 underline underline-offset-4">
      Открыть проверку сертификата →
    </Link>
    {certificate.valid !== false && <a href={`/api/certificates/${encodeURIComponent(certificate.code)}/pdf`} className="mt-3 inline-flex font-semibold text-emerald-900 underline underline-offset-4">Скачать PDF</a>}
  </section>;
}
