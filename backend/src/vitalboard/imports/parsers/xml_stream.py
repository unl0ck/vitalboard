"""Liest das XML eines Apple-Exports stückweise und mit gleichbleibendem Speicher."""

import re
import zipfile
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO
from xml.parsers import expat

CHUNK = 1024 * 1024
MAX_HEADER = 1024 * 1024
DOCTYPE = re.compile(rb"<!DOCTYPE[^\[>]*(\[.*?\]\s*)?>", re.DOTALL)


class InvalidFileError(Exception):
    """Fehler, dessen Text der Person angezeigt werden darf."""


@contextmanager
def open_export(path: Path) -> Iterator[tuple[IO[bytes], int]]:
    """Öffnet export.zip oder export.xml. Liefert Datenstrom und entpackte Größe."""
    if not zipfile.is_zipfile(path):
        with path.open("rb") as file:
            yield file, path.stat().st_size
        return
    with zipfile.ZipFile(path) as archive:
        names = [
            info
            for info in archive.infolist()
            if info.filename.lower().endswith(".xml") and "cda" not in info.filename.lower()
        ]
        if not names:
            raise InvalidFileError("Im ZIP fehlt die Datei export.xml")
        biggest = max(names, key=lambda info: info.file_size)
        with archive.open(biggest) as file:
            yield file, biggest.file_size


def without_doctype(head: bytes) -> bytes:
    if b"<!DOCTYPE" not in head:
        return head
    cleaned, count = DOCTYPE.subn(b"", head, count=1)
    if not count:
        raise InvalidFileError("Der Kopf der XML-Datei ist unvollständig")
    return cleaned


def parse_elements(
    path: Path,
    on_start: Callable[[str, dict[str, str]], None],
    on_end: Callable[[str], None],
    on_progress: Callable[[int], None],
    max_bytes: int,
) -> None:
    """Ruft on_start und on_end je Element auf, on_progress mit 0 bis 100."""

    def reject(*_: object) -> None:
        raise InvalidFileError("Die XML-Datei enthält nicht erlaubte Definitionen")

    parser = expat.ParserCreate()
    parser.StartElementHandler = on_start
    parser.EndElementHandler = on_end
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject

    try:
        with open_export(path) as (file, size):
            head = b""
            # Der Kopf muss vollständig vorliegen, bevor die DTD entfernt werden kann.
            while b"<HealthData" not in head:
                chunk = file.read(CHUNK)
                head += chunk
                if not chunk or len(head) > MAX_HEADER + CHUNK:
                    raise InvalidFileError("Das ist kein Export aus Apple Health")
            read = len(head)
            parser.Parse(without_doctype(head), False)
            while chunk := file.read(CHUNK):
                read += len(chunk)
                if read > max_bytes:
                    raise InvalidFileError("Die entpackte Datei ist zu groß")
                parser.Parse(chunk, False)
                on_progress(min(99, read * 100 // max(size, 1)))
            parser.Parse(b"", True)
    except expat.ExpatError as error:
        raise InvalidFileError(f"Die XML-Datei ist beschädigt (Zeile {error.lineno})") from error
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        NotImplementedError,
        RuntimeError,
    ) as error:
        raise InvalidFileError("Die ZIP-Datei ist beschädigt oder verschlüsselt") from error
