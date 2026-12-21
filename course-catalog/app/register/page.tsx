"use client";
import { useActionState } from "react";
import { register } from "./actions";
export default function RegisterPage() {
  const [state, action, pending] = useActionState(register, undefined);
  return <section className="mx-auto max-w-md rounded-2xl border bg-white p-8 shadow-sm">
    <h1 className="mb-6 text-2xl font-bold">Создать аккаунт</h1>
    <form action={action} className="space-y-4">
      <label className="block">Имя<input name="name" minLength={2} maxLength={120} autoComplete="name" required className="mt-1 w-full rounded border px-3 py-2" /></label>
      <label className="block">Email<input name="email" type="email" autoComplete="email" required className="mt-1 w-full rounded border px-3 py-2" /></label>
      <label className="block">Пароль<input name="password" type="password" minLength={15} maxLength={128} autoComplete="new-password" required className="mt-1 w-full rounded border px-3 py-2" /></label>
      {state?.error && <p role="alert" className="text-sm text-red-700">{state.error}</p>}
      <button disabled={pending} className="w-full rounded bg-red-600 px-4 py-2 font-semibold text-white disabled:opacity-50">{pending ? "Создаём…" : "Зарегистрироваться"}</button>
    </form>
  </section>;
}
