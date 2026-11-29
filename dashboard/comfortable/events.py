"""In-process pub/sub that feeds the browser's Server-Sent Events stream."""
import asyncio
import json
import time

from aiohttp import web


class EventBus:
    def __init__(self):
        self._subscribers: set[asyncio.Queue] = set()
        self._last_sent: dict[str, float] = {}
        self._pending: dict[str, tuple] = {}  # throttle key -> the newest (kind, data) held back

    def has_subscribers(self):
        return bool(self._subscribers)

    def publish(self, kind, data, throttle_key=None, min_interval=0.0):
        """Send an event to every connected browser.

        With throttle_key, at most one event per min_interval seconds goes out for that key (progress,
        previews). One that comes too soon is held back, and the newest held back is sent when the interval
        is over: the last one of a burst always arrives. Dropping it instead left the Serene screen on an
        older preview than the newest, and a job's last progress unsent.
        """
        if throttle_key is not None:
            now = time.monotonic()
            wait = min_interval - (now - self._last_sent.get(throttle_key, 0.0))
            if wait > 0:
                first = throttle_key not in self._pending
                self._pending[throttle_key] = (kind, data)
                if first:
                    try:
                        asyncio.get_running_loop().call_later(wait, self._flush, throttle_key)
                    except RuntimeError:  # no event loop here (a test, a thread): drop it as before
                        self._pending.pop(throttle_key, None)
                return
            self._last_sent[throttle_key] = now
        self._send(kind, data)

    def _flush(self, key):
        held = self._pending.pop(key, None)
        if held:
            self._last_sent[key] = time.monotonic()
            self._send(*held)

    def _send(self, kind, data):
        msg = f"event: {kind}\ndata: {json.dumps(data, default=str)}\n\n"
        for q in list(self._subscribers):
            if q.qsize() < 500:  # a stalled client must not grow memory forever
                q.put_nowait(msg)

    async def stream(self, request, snapshot):
        resp = web.StreamResponse(headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        })
        await resp.prepare(request)
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(q)
        try:
            await resp.write(f"event: snapshot\ndata: {json.dumps(await snapshot(), default=str)}\n\n".encode())
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    msg = ": keep-alive\n\n"
                await resp.write(msg.encode())
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            self._subscribers.discard(q)
        return resp


bus = EventBus()
