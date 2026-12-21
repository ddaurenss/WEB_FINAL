"use server";
import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";

type Field = "name" | "email" | "password";
export type RegisterState = { error?: string; fields?: Partial<Record<Field, string>>; name?: string; email?: string } | undefined;

export async function register(_state: RegisterState, formData: FormData): Promise<RegisterState> {
  const payload = { name: String(formData.get("name") ?? "").trim(), email: String(formData.get("email") ?? "").trim(), password: String(formData.get("password") ?? "") };
  try {
    const response = await fetch(`${API_URL}/auth/register`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store" });
    if (!response.ok) {
      const fields: Partial<Record<Field, string>> = {};
      if (response.status === 409) fields.email = "Этот email уже зарегистрирован";
      if (response.status === 422) {
        const body = await response.json() as { errors?: Array<{ field: string; message: string }> };
        for (const item of body.errors ?? []) {
          if (item.field === "name") fields.name = "Укажите имя длиной от 2 до 120 символов";
          if (item.field === "email") fields.email = "Проверьте адрес email";
          if (item.field === "password") fields.password = "Пароль должен содержать 15–128 символов";
        }
      }
      return { name: payload.name, email: payload.email, fields, error: Object.keys(fields).length ? undefined : "Не удалось создать аккаунт. Попробуйте ещё раз." };
    }
    const result = await response.json() as { access_token: string; refresh_token: string; expires_in: number; refresh_expires_in: number };
    await saveToken(result.access_token, result.expires_in, result.refresh_token, result.refresh_expires_in);
  } catch { return { name: payload.name, email: payload.email, error: "Сервис регистрации временно недоступен" }; }
  redirect("/account");
}
