"""FastAPI entry point for AERIS — Agentic Emergency Response & Intelligence System."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analysis,
    detections,
    disasters,
    geospatial,
    planning,
    reports,
    roads,
    upload,
    verification,
)
from app.config import get_settings
from app.database.database import init_db
from app.services.image_processing import get_vision_runtime_status
from app.utils.error_handling import (
    AerisError,
    aeris_exception_handler,
    unhandled_exception_handler,
)
from app.utils.logging import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    logger.info("AERIS database initialized at %s", settings.database_url)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AERIS — Agentic Emergency Response & Intelligence System",
        description="From Disaster Data to Response Decisions. Decision-support API with explicit provenance.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AerisError, aeris_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.include_router(disasters.router)
    app.include_router(upload.router)
    app.include_router(analysis.router)
    app.include_router(detections.router)
    app.include_router(geospatial.router)
    app.include_router(roads.router)
    app.include_router(planning.router)
    app.include_router(verification.router)
    app.include_router(reports.router)

    @app.get("/api/health", tags=["Health"])
    def health():
        return {
            "status": "ok",
            "service": "AERIS",
            "environment": settings.aeris_env,
            "llm_provider": settings.llm_provider,
            "vision_runtime": get_vision_runtime_status(),
        }

    return app


app = create_app()
