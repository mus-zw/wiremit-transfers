"""One error format for every response:

    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    """Raise this from an endpoint to return a structured error."""

    def __init__(self, status_code: int, code: str, message: str, details=None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def error_response(status_code: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI returns 422 by default; this API returns 400 for any invalid input.
    details = []
    for err in exc.errors():
        # loc is like ("body", "amount") or ("path", "transfer_id").
        field = ".".join(str(part) for part in err["loc"] if part not in ("body", "path", "query"))
        details.append({"field": field, "message": err["msg"]})
    return error_response(400, "VALIDATION_ERROR", "Request is invalid", details)


async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # e.g. 404 for an unknown URL or 405 for a wrong method, in the same format.
    return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Anything we did not anticipate (e.g. database down): same format, no internals leaked.
    return error_response(500, "INTERNAL_ERROR", "Something went wrong")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
