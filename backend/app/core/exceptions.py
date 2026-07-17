from fastapi import FastAPI, Request
from fastapi.responses import ORJSONResponse


class AppError(Exception):
    def __init__(self, message: str, *, code: str = "APP_ERROR", status_code: int = 400) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="NOT_FOUND", status_code=404)


class ResumeParseError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="RESUME_PARSE_ERROR", status_code=422)


class ExternalServiceError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="EXTERNAL_SERVICE_ERROR", status_code=502)


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": "服务暂时不可用，请稍后重试"},
        )
