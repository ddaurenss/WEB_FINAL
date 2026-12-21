"use server";
import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";
export type RegisterState = { error?: string } | undefined;
export async function register(_state: RegisterState, formData: FormData): Promise<RegisterState> {
  const payload = { name: String(formData.get("name") ?? "").trim(), email: String(formData.get("email") ?? "").trim(), password: String(formData.get("password") ?? "") };
  try {
    const response = await fetch(`${API_URL}/auth/register`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store" });
    if (!response.ok) return { error: response.status === 409 ? "Этот email уже зарегистрирован" : "Проверьте имя, email и пароль (15–128 символов)" };
    const result = await response.json() as { access_token: string; refresh_token: string; expires_in: number; refresh_expires_in: number };
    await saveToken(result.access_token, result.expires_in, result.refresh_token, result.refresh_expires_in);
  } catch { return { error: "Сервис регистрации временно недоступен" }; }
  redirect("/account");
}
