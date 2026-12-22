from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, status: int, code: str, fields: dict[str, str] | None = None):
        self.status = status
        self.code = code
        self.fields = fields or {}


def error_response(status: int, code: str, fields: dict[str, str] | None = None):
    return JSONResponse(
        {"error": {"code": code, "fields": fields or {}}}, status_code=status
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def application_error(request: Request, error: AppError):
        return error_response(error.status, error.code, error.fields)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        fields = {
            ".".join(str(part) for part in issue["loc"][1:]) or "form": (
                issue.get("ctx", {}).get("error_code") or "invalid_value"
            )
            for issue in error.errors()
        }
        return error_response(422, "validation_error", fields)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        response = error_response(
            error.status_code,
            {
                404: "not_found",
                405: "method_not_allowed",
            }.get(error.status_code, "request_failed"),
        )
        response.headers.update(error.headers or {})
        return response

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        return error_response(500, "server_error")
