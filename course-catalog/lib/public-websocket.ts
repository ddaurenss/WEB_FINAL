// Resolve at runtime so Docker builds do not freeze the Render address.
export function publicWebSocketUrl(): string {
  const api = process.env.API_URL;
  const configured = process.env.WS_PUBLIC_URL ??
    (api?.startsWith("https://") ? api : process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws");
  const url = new URL(configured);
  if (url.protocol === "https:") url.protocol = "wss:";
  if (url.protocol === "http:") url.protocol = "ws:";
  if (url.pathname === "/") url.pathname = "/ws";
  return url.toString();
}
