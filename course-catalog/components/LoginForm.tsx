"use client";
import { useActionState } from "react";
import { login } from "@/app/login/actions";
export function LoginForm({ nextPath, expired }: { nextPath: string; expired: boolean }) {
  const [state, action, pending] = useActionState(login, undefined);
  return <section className="mx-auto max-w-md rounded-xl border bg-white p-8 shadow-sm"><h1 className="mb-2 text-2xl font-bold">Войти</h1><p className="mb-6 text-sm text-zinc-600">Используйте учётную запись каталога курсов.</p>
    <form action={action} className="space-y-4"><input type="hidden" name="next" value={nextPath} />
      {expired && <p role="alert" className="rounded bg-amber-50 p-3 text-sm text-amber-900">Сессия истекла. Войдите снова, чтобы продолжить.</p>}
      <label className="block text-sm font-medium">E-mail<input name="email" type="email" required autoComplete="email" defaultValue={state?.email} aria-invalid={Boolean(state?.fields?.email)} aria-describedby={state?.fields?.email ? "login-email-error" : undefined} className="mt-1 block w-full rounded-md border px-3 py-2" /></label>
      {state?.fields?.email && <p id="login-email-error" role="alert" className="text-sm text-red-700">{state.fields.email}</p>}
      <label className="block text-sm font-medium">Пароль<input name="password" type="password" required autoComplete="current-password" aria-invalid={Boolean(state?.fields?.password)} aria-describedby={state?.fields?.password ? "login-password-error" : undefined} className="mt-1 block w-full rounded-md border px-3 py-2" /></label>
      {state?.fields?.password && <p id="login-password-error" role="alert" className="text-sm text-red-700">{state.fields.password}</p>}
      {state?.error && <p role="alert" className="text-sm text-red-700">{state.error}</p>}
      <button disabled={pending} className="w-full rounded-md bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-60">{pending ? "Входим…" : "Войти"}</button>
    </form></section>;
}
