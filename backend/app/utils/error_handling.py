"""Centralised error classes and FastAPI exception handlers."""

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from app.utils.logging import logger


class AerisError(Exception):
    """Domain error with safe client-facing message and HTTP status."""

    def __init__(self, message: str, status_code: int = 400, code: str = "AERIS_ERROR"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


async def aeris_exception_handler(request: Request, exc: AerisError) -> JSONResponse:
    logger.warning("Domain error [%s] on %s: %s", exc.code, request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected server error occurred. Check backend logs for details.",
            }
        },
    )


def ensure_found(obj, entity_name: str, entity_id):
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{entity_name} with id '{entity_id}' was not found.",
        )
    return obj
