"use client";

import { useEffect, useState } from "react";

type Certificate = { code: string; student_name: string; course_title: string; issued_at: string; revoked_at: string | null };

export function AdminCertificateList() {
  const [certificates, setCertificates] = useState<Certificate[]>([]);
  const [message, setMessage] = useState("");
  useEffect(() => {
    void fetch("/api/admin/certificates", { cache: "no-store" }).then(async (response) => {
      if (!response.ok) throw new Error("forbidden");
      setCertificates(await response.json() as Certificate[]);
    }).catch(() => setMessage("Не удалось загрузить сертификаты."));
  }, []);
  async function revoke(code: string) {
    const response = await fetch(`/api/admin/certificates/${encodeURIComponent(code)}/revoke`, { method: "POST" });
    if (!response.ok) { setMessage("Не удалось отозвать сертификат."); return; }
    const revoked = new Date().toISOString();
    setCertificates((current) => current.map((item) => item.code === code ? { ...item, revoked_at: revoked } : item));
  }
  return <section className="space-y-3">{message && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{message}</p>}{certificates.length ? <ul className="space-y-3">{certificates.map((item) => <li key={item.code} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-white p-4"><div><p className="font-bold">{item.student_name} · {item.course_title}</p><code className="text-xs text-zinc-500">{item.code}</code><p className="mt-1 text-xs text-zinc-500">Выдан {new Date(item.issued_at).toLocaleDateString("ru-RU")} · {item.revoked_at ? "Отозван" : "Действует"}</p></div>{!item.revoked_at && <button type="button" onClick={() => void revoke(item.code)} className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-700">Отозвать</button>}</li>)}</ul> : <p className="rounded-xl border bg-white p-5 text-zinc-600">Сертификатов пока нет.</p>}</section>;
}
