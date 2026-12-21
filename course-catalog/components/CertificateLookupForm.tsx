"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

export function CertificateLookupForm() {
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const router = useRouter();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = code.trim().toUpperCase();
    if (!normalized) {
      setError("Введите код сертификата.");
      return;
    }
    setError("");
    router.push(`/verify/${encodeURIComponent(normalized)}`);
  }

  return <form action="/verify" method="get" onSubmit={submit} className="mt-5 space-y-3">
    <label htmlFor="certificate-code" className="block text-sm font-semibold">Код сертификата</label>
    <input
      id="certificate-code"
      name="code"
      value={code}
      onChange={(event) => setCode(event.target.value)}
      autoComplete="off"
      placeholder="WEB-0123ABCD…"
      className="w-full rounded-lg border px-3 py-2 font-mono uppercase outline-none focus-visible:ring-2 focus-visible:ring-red-600"
      aria-describedby={error ? "certificate-error" : undefined}
    />
    {error && <p id="certificate-error" role="alert" className="text-sm text-red-700">{error}</p>}
    <button type="submit" className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white hover:bg-red-700">Проверить сертификат</button>
  </form>;
}
