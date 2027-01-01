"""Gemeinsame Form aller Parser: eine Folge von Paketen."""

import queue
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from vitalboard.config import Settings
from vitalboard.samples.writer import RingsRow, SampleRow
from vitalboard.workouts.writer import WorkoutRow

BATCH_SIZE = 20_000
MAX_INVALID_LINES = 5


@dataclass(slots=True)
class Batch:
    samples: list[SampleRow] = field(default_factory=list)
    workouts: list[WorkoutRow] = field(default_factory=list)
    rings: list[RingsRow] = field(default_factory=list)
    read: int = 0
    invalid: int = 0
    invalid_lines: list[int] = field(default_factory=list)
    skipped_types: Counter[str] = field(default_factory=Counter)

    @property
    def rows(self) -> int:
        return len(self.samples) + len(self.workouts) + len(self.rings)


Progress = Callable[[int], None]
Parser = Callable[[Path, Settings, Progress], Iterator[Batch]]


class _Stopped(BaseException):
    """Der Abnehmer hat aufgegeben. BaseException, damit kein Parser es abfängt."""


def threaded(produce: Callable[[Callable[[Batch], None]], None]) -> Iterator[Batch]:
    """Macht aus einem Parser mit Rückrufen eine Folge, mit begrenztem Speicher."""
    items: queue.Queue[Batch | BaseException | None] = queue.Queue(maxsize=4)
    stop = threading.Event()

    def put(item: Batch | BaseException | None) -> None:
        while not stop.is_set():
            try:
                items.put(item, timeout=0.2)
                return
            except queue.Full:
                continue
        raise _Stopped

    def run() -> None:
        try:
            produce(put)
            put(None)
        except _Stopped:
            pass
        except BaseException as error:
            put(error)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    try:
        while (item := items.get()) is not None:
            if isinstance(item, BaseException):
                raise item
            yield item
    finally:
        stop.set()
        worker.join()
