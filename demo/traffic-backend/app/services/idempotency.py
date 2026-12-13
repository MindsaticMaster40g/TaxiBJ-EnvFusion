"""Idempotency-Key deposu: aynı isteğin iki kez işlenmesini engeller (bellek içi)."""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class IdemEntry:
    fingerprint: str
    payload: Any
    expires_at: float


class IdempotencyStore:
    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.time):
        self._ttl = ttl_seconds
        self._clock = clock
        self._entries: dict[tuple[str, str], IdemEntry] = {}
        self._locks: dict[tuple[str, str], threading.Lock] = {}
        self._mutex = threading.Lock()

    @contextmanager
    def key_lock(self, scope: str, key: str):
        """Aynı anahtarlı eşzamanlı istekleri sıraya sokar (çift tık)."""
        with self._mutex:
            lock = self._locks.setdefault((scope, key), threading.Lock())
        with lock:
            yield

    def get(self, scope: str, key: str) -> IdemEntry | None:
        with self._mutex:
            entry = self._entries.get((scope, key))
            if entry and self._clock() >= entry.expires_at:
                del self._entries[(scope, key)]
                return None
            return entry

    def put(self, scope: str, key: str, fingerprint: str, payload: Any) -> None:
        with self._mutex:
            self._entries[(scope, key)] = IdemEntry(fingerprint, payload, self._clock() + self._ttl)

    def sweep(self) -> None:
        now = self._clock()
        with self._mutex:
            for k in [k for k, e in self._entries.items() if now >= e.expires_at]:
                del self._entries[k]
            for k in [k for k, lock in self._locks.items() if k not in self._entries and not lock.locked()]:
                del self._locks[k]
