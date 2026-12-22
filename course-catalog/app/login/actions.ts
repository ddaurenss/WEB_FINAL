"use server";
import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";

export type LoginState = { error?: string; email?: string; fields?: { email?: string; password?: string } } | undefined;

function safeNextPath(value: string): string {
  try {
    if (!value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return "/account";
    const target = new URL(value, "https://course-catalog.invalid");
    if (target.origin !== "https://course-catalog.invalid") return "/account";
    return `${target.pathname}${target.search}${target.hash}`;
  } catch {
    return "/account";
  }
}

export async function login(_state: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const nextPath = safeNextPath(String(formData.get("next") ?? "/account"));
  const fields: { email?: string; password?: string } = {};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) fields.email = "Введите корректный email.";
  if (!password || password.length > 128) fields.password = "Введите пароль длиной до 128 символов.";
  if (Object.keys(fields).length) return { email, fields };
  let response: Response;
  try {
    response = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username: email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "Сервис входа временно недоступен. Попробуйте ещё раз.", email };
  }
  if (response.status === 429) return { error: "Слишком много попыток входа. Попробуйте позже.", email };
  if (response.status >= 500) return { error: "Сервис входа временно недоступен. Попробуйте ещё раз.", email };
  if (!response.ok) return { error: "Неверный email или пароль.", email };
  const data = await response.json() as { access_token: string; expires_in: number };
  await saveToken(data.access_token, data.expires_in);
  redirect(nextPath);
}
