import { NextRequest, NextResponse } from "next/server";

const SESSION_COOKIE = "session";
const REFRESH_COOKIE = "refresh_session";
const PROTECTED_PREFIXES = ["/account", "/my-courses", "/favorites", "/assistant", "/admin"];

type RenewedToken = { access_token: string; expires_in: number };

function tokenNeedsRefresh(token: string | undefined): boolean {
  if (!token) return true;
  try {
    const payload = token.split(".")[1];
    if (!payload) return true;
    const decoded = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/"))) as { exp?: number };
    return typeof decoded.exp !== "number" || decoded.exp - Date.now() / 1000 < 60;
  } catch {
    return true;
  }
}

async function renewAccess(refreshToken: string): Promise<RenewedToken | null> {
  try {
    const response = await fetch(`${process.env.API_URL ?? "http://api:8000"}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return null;
    const result = await response.json() as RenewedToken;
    return typeof result.access_token === "string" && Number.isFinite(result.expires_in) ? result : null;
  } catch {
    return null;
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

  let access = request.cookies.get(SESSION_COOKIE)?.value;
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;
  let renewed: RenewedToken | null = null;
  let refreshFailed = false;
  if (refresh && tokenNeedsRefresh(access)) {
    renewed = await renewAccess(refresh);
    if (renewed) {
      access = renewed.access_token;
      request.cookies.set(SESSION_COOKIE, renewed.access_token);
    } else {
      refreshFailed = true;
      access = undefined;
      request.cookies.delete(SESSION_COOKIE);
      request.cookies.delete(REFRESH_COOKIE);
    }
  }

  const pathname = request.nextUrl.pathname;
  const protectedPage = PROTECTED_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)) ||
    /^\/courses\/[^/]+\/lessons\/[^/]+$/.test(pathname);
  if (protectedPage && !access) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname + request.nextUrl.search);
    login.searchParams.set("reason", refreshFailed ? "expired" : "signin");
    return NextResponse.redirect(login);
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  if (renewed) {
    response.cookies.set(SESSION_COOKIE, renewed.access_token, {
      httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: renewed.expires_in,
    });
  } else if (refreshFailed) {
    response.cookies.delete(SESSION_COOKIE);
    response.cookies.delete(REFRESH_COOKIE);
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
