import { NextRequest, NextResponse } from "next/server";

const SESSION_COOKIE = "session";
const REFRESH_COOKIE = "refresh_session";
const PROTECTED_PREFIXES = ["/account", "/my-courses", "/favorites", "/assistant", "/admin"];

function tokenExpired(token: string | undefined): boolean {
  if (!token) return true;
  try {
    const payload = token.split(".")[1];
    const decoded = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/"))) as { exp?: number };
    return typeof decoded.exp !== "number" || decoded.exp <= Date.now() / 1000;
  } catch {
    return true;
  }
}

export async function proxy(request: NextRequest) {
  const nonce = btoa(crypto.randomUUID());
  const isDev = process.env.NODE_ENV === "development";
  const wsUrl = new URL(process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws");
  if (wsUrl.protocol === "https:") wsUrl.protocol = "wss:";
  if (wsUrl.protocol === "http:") wsUrl.protocol = "ws:";
  if (wsUrl.pathname === "/") wsUrl.pathname = "/ws";
  const wsOrigin = wsUrl.origin;
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    `style-src 'self' 'nonce-${nonce}'`,
    "img-src 'self' data: blob:",
    "font-src 'self'",
    `connect-src 'self' ${wsOrigin}`,
    "media-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const access = request.cookies.get(SESSION_COOKIE)?.value;
  const expired = Boolean(access) && tokenExpired(access);
  const refreshPresent = Boolean(request.cookies.get(REFRESH_COOKIE)?.value || request.cookies.get("session_seen")?.value);

  const pathname = request.nextUrl.pathname;
  const protectedPage = PROTECTED_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)) ||
    /^\/courses\/[^/]+\/lessons\/[^/]+$/.test(pathname);
  if (protectedPage && (!access || expired)) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname + request.nextUrl.search);
    if (expired || (!access && refreshPresent)) login.searchParams.set("expired", "1");
    const response = NextResponse.redirect(login);
    if (expired || refreshPresent) {
      response.cookies.delete(SESSION_COOKIE);
      response.cookies.delete(REFRESH_COOKIE);
      response.cookies.delete("session_seen");
    }
    return response;
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  if (expired) {
    response.cookies.delete(SESSION_COOKIE);
    response.cookies.delete(REFRESH_COOKIE);
    response.cookies.delete("session_seen");
  }
  response.headers.set("Content-Security-Policy", csp);
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("X-Frame-Options", "DENY");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  if (request.nextUrl.protocol === "https:") {
    response.headers.set("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload");
  }
  return response;
}

export const config = {
  matcher: [
    {
      source: "/((?!api/lessons/[^/]+/(?:video|video-upload)|_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
