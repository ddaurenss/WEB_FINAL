"""Single-process WebSocket event hub with one-use short-lived tickets."""
import asyncio
import secrets
import threading
import time

from fastapi import WebSocket, WebSocketDisconnect


class EventHub:
    def __init__(self):
        self.loop = None
        self.tickets = {}
        self.clients = {}
        self.lock = threading.Lock()
    def issue(self, user_id: int) -> str:
        ticket = secrets.token_urlsafe(32)
        with self.lock:
            now = time.monotonic()
            self.tickets = {key: value for key, value in self.tickets.items() if value[1] >= now}
            if sum(1 for owner, _ in self.tickets.values() if owner == user_id) >= 5:
                raise ValueError("Too many outstanding WebSocket tickets")
            self.tickets[ticket] = (user_id, now + 30)
        return ticket
    def consume(self, ticket: str):
        with self.lock:
            value = self.tickets.pop(ticket, None)
        if not value or value[1] < time.monotonic(): return None
        return value[0]
    async def broadcast(self, event: dict):
        for user_id, sockets in list(self.clients.items()):
            for socket in list(sockets):
                try: await socket.send_json(event)
                except (OSError, RuntimeError, WebSocketDisconnect): self.disconnect(user_id, socket)
    def emit(self, event: dict):
        if self.loop and self.loop.is_running(): asyncio.run_coroutine_threadsafe(self.broadcast(event), self.loop)
    def disconnect(self, user_id: int, socket: WebSocket):
        sockets = self.clients.get(user_id, set()); sockets.discard(socket)
        if not sockets: self.clients.pop(user_id, None)

hub = EventHub()
