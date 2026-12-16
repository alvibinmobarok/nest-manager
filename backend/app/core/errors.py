"""Domain errors raised by services and turned into JSON HTTP responses.

Services never import FastAPI; they raise these errors and main.py converts them,
which keeps business logic (services) separate from the web layer (routers).
"""

from fastapi import Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadRequest(DomainError):
    status_code = 400


class NotFound(DomainError):
    status_code = 404


class Forbidden(DomainError):
    status_code = 403


class Conflict(DomainError):
    status_code = 409


def get_or_404(db, model, obj_id, label: str | None = None):
    obj = db.get(model, obj_id)
    if obj is None:
        raise NotFound(f"{label or model.__name__} not found.")
    return obj


async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})
