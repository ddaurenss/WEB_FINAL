import "server-only";
import { cookies } from "next/headers";
import { API_URL } from "./api";

export const COOKIE = "session";
export const REFRESH_COOKIE = "refresh_session";

export async function saveToken(token: string, maxAge: number, refreshToken?: string, refreshMaxAge = 30 * 24 * 60 * 60) {
  const store = await cookies();
  store.set(COOKIE, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge,
  });
  if (refreshToken) {
    store.set(REFRESH_COOKIE, refreshToken, {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: refreshMaxAge,
    });
  }
}

export async function readToken() {
  return (await cookies()).get(COOKIE)?.value;
}

export async function deleteSession() {
  const store = await cookies();
  const refreshToken = store.get(REFRESH_COOKIE)?.value;
  if (refreshToken) {
    try {
      await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
        cache: "no-store",
        signal: AbortSignal.timeout(5000),
      });
    } catch {
      // Browser cookies are cleared even if the API is currently unavailable.
    }
  }
  store.delete(COOKIE);
  store.delete(REFRESH_COOKIE);
}

export async function readRefreshToken() {
  return (await cookies()).get(REFRESH_COOKIE)?.value;
}
