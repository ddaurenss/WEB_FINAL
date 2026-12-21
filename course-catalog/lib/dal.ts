import "server-only";
import { redirect } from "next/navigation";
import { API_URL } from "./api";
import { readToken } from "./session";

export type SessionUser = { id: number; email: string; role: string; student_id: number | null };

export async function verifySession(nextPath = "/account"): Promise<SessionUser> {
  const token = await readToken();
  const destination = `/login?next=${encodeURIComponent(nextPath)}`;
  if (!token) redirect(destination);
  const response = await fetch(`${API_URL}/me`, {
    headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
  });
  if (response.status === 401) redirect(`${destination}&expired=1`);
  if (!response.ok) throw new Error(`Session check failed: ${response.status}`);
  return response.json() as Promise<SessionUser>;
}
