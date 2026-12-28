import time
from collections import defaultdict, deque

from fastapi import HTTPException


class Throttle:
    """Zählt Fehlversuche in einem gleitenden Zeitfenster.

    Der Zähler lebt im Arbeitsspeicher: Die App läuft bewusst als ein Prozess.
    """

    def __init__(self, window_seconds: float = 900, max_keys: int = 10_000) -> None:
        self.window = window_seconds
        self.max_keys = max_keys
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)

    def check(self, limits: dict[str, int]) -> None:
        now = time.monotonic()
        for key, limit in limits.items():
            if (entries := self._failures.get(key)) is None:
                continue
            while entries and entries[0] < now - self.window:
                entries.popleft()
            if len(entries) >= limit:
                wait = int(entries[0] + self.window - now) + 1
                raise HTTPException(
                    429,
                    f"Zu viele Fehlversuche. Bitte in {wait // 60 + 1} Minuten erneut versuchen.",
                    headers={"Retry-After": str(wait)},
                )

    def fail(self, keys: dict[str, int]) -> None:
        if len(self._failures) > self.max_keys:
            cutoff = time.monotonic() - self.window
            for key in [k for k, v in self._failures.items() if not v or v[-1] < cutoff]:
                del self._failures[key]
        for key in keys:
            self._failures[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


throttle = Throttle()
