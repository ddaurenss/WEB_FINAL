"use server";
import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";

export type LoginState = { error?: string; email?: string } | undefined;

export async function login(_state: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const requested = String(formData.get("next") ?? "/account");
  const nextPath = requested.startsWith("/") && !requested.startsWith("//") && !requested.includes("\\") ? requested : "/account";
  let response: Response;
  try {
    response = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username: email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "Authentication service is unavailable", email };
  }
  if (!response.ok) return { error: "Invalid e-mail or password", email };
  const data = await response.json() as { access_token: string };
  await saveToken(data.access_token, 15 * 60);
  redirect(nextPath);
}
