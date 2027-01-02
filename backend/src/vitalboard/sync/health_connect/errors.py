"""Antworten im Umschlag, den HealthLog Sync erwartet."""

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class HealthConnectError(Exception):
    def __init__(
        self, status: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


async def handle(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HealthConnectError)  # noqa: S101 - nur für die Typprüfung
    body = {"data": None, "error": error.message, "meta": {"errorCode": error.code}}
    return JSONResponse(body, error.status, headers=error.headers)


def ok(data: Any) -> dict[str, Any]:
    return {"data": data, "error": None}
