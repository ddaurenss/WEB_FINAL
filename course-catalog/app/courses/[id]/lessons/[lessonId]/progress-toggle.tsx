"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { CertificateCard, type Certificate } from "@/components/CertificateCard";

export function ProgressToggle({ lessonId, initialCompleted = false, initialCertificate = null }: {
  lessonId: number;
  initialCompleted?: boolean;
  initialCertificate?: Certificate | null;
}) {
  const [complete, setComplete] = useState(initialCompleted); const [pending, setPending] = useState(false); const [error, setError] = useState("");
  const [certificate, setCertificate] = useState<Certificate | null>(initialCertificate);
  const router = useRouter();
  async function toggle() {
    setPending(true); setError("");
    try {
      const response = await fetch(`/api/lessons/${lessonId}/progress`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ completed: !complete }) });
      if (!response.ok) throw new Error();
      const result = await response.json() as { certificate: Certificate | null };
      setComplete(!complete);
      if (result.certificate) setCertificate(result.certificate);
      router.refresh();
    }
    catch { setError("Не удалось сохранить прогресс. Попробуйте ещё раз."); } finally { setPending(false); }
  }
  return <div className="space-y-3">
    <button onClick={toggle} disabled={pending} aria-pressed={complete} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{pending ? "Сохраняем…" : complete ? "✓ Пройдено (снять отметку)" : "Отметить пройденным"}</button>
    {error && <p role="alert" className="text-red-700">{error}</p>}
    {certificate && <CertificateCard certificate={certificate} />}
  </div>;
}
