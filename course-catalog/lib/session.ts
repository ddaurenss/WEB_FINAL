import "server-only";
import { cookies } from "next/headers";

export const COOKIE = "session";
export const SESSION_SEEN_COOKIE = "session_seen";

export async function saveToken(token: string, maxAge: number) {
  const store = await cookies();
  const options = {
    httpOnly: true, secure: process.env.NODE_ENV === "production",
    sameSite: "lax" as const, path: "/", maxAge,
  };
  store.set(COOKIE, token, options);
  store.set(SESSION_SEEN_COOKIE, "1", { ...options, maxAge: 7 * 24 * 60 * 60 });
  store.delete("refresh_session");
}

export async function readToken() {
  return (await cookies()).get(COOKIE)?.value;
}

export async function deleteSession() {
  const store = await cookies();
  store.delete(COOKIE);
  store.delete("refresh_session");
  store.delete(SESSION_SEEN_COOKIE);
}
