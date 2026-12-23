"""FastAPI entrypoint for EnquiryOS (Module 01 prototype + Module 02 persistence)."""

import json
import logging
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Any

from db.seed import seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine, inspect

from apps.api.config import Settings, get_settings
from apps.api.enquiries.errors import DomainError
from apps.api.enquiries.schemas import (
    EnquiryEvaluationResponse,
    ProcessEnquiryRequest,
    RecalculateEnquiryRequest,
)
from apps.api.enquiries.service import EnquiryPrototypeService
from apps.api.quotes.catalog import load_catalog
from apps.api.quotes.schemas import CatalogProductRow
from apps.api.routes_admin import router as admin_router
from apps.api.routes_auth import router as auth_router
from apps.api.routes_channels import router as channels_router
from apps.api.routes_evals import router as evals_router
from apps.api.routes_intent import router as intent_router
from apps.api.routes_knowledge import router as knowledge_router
from apps.api.routes_memory import router as memory_router
from apps.api.routes_pilot import router as pilot_router
from apps.api.routes_scalability import metrics_router
from apps.api.routes_scalability import router as scalability_router
from apps.api.routes_v1 import router as v1_router
from apps.api.routes_workspace import router as workspace_router
from apps.api.scalability.metrics import get_metrics_collector


class HealthResponse(BaseModel):
    """Basic service health status."""

    status: str
    module: str
    model_provider: str
    groq_configured: bool
    database_ready: bool = False


class FixturesResponse(BaseModel):
    """Fixture catalogue and labelled sample enquiries for the Module 01 prototype UI."""

    products: list[CatalogProductRow]
    enquiries: dict[str, Any]


def _get_correlation_id(request: Request) -> str:
    corr_id = getattr(request.state, "correlation_id", None)
    if isinstance(corr_id, str) and corr_id:
        return corr_id
    return f"req_{uuid.uuid4().hex[:12]}"


def create_app(
    settings: Settings | None = None,
    *,
    db_engine: Engine | None = None,
    auto_seed: bool = True,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    runtime_settings = settings or get_settings()
    engine = db_engine or create_db_engine(
        runtime_settings.database_url,
        pool_size=runtime_settings.db_pool_size,
        max_overflow=runtime_settings.db_max_overflow,
        pool_timeout=runtime_settings.db_pool_timeout_seconds,
        use_nullpool=runtime_settings.db_use_nullpool,
    )
    session_factory = create_session_factory(engine)

    def _ensure_database_ready(application: FastAPI, *, allow_seed: bool) -> bool:
        if getattr(application.state, "database_ready", False):
            return True
        try:
            insp = inspect(engine)
            if (
                insp.has_table("organisations")
                and insp.has_table("users")
                and insp.has_table("memberships")
                and insp.has_table("products")
            ):
                if allow_seed:
                    dev_pw = (
                        "enquiryos-dev-pass"
                        if runtime_settings.app_env.lower() in {"development", "local", "test"}
                        else None
                    )
                    with session_factory() as session:
                        seed_default_workspace(
                            session,
                            runtime_settings.products_csv_path,
                            dev_password=dev_pw,
                        )
                application.state.database_ready = True
                return True
        except Exception as exc:
            logging.getLogger(__name__).warning("Database readiness check failed: %s", exc)
            application.state.database_ready = False
        return False

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
        application.state.database_ready = False
        if auto_seed:
            _ensure_database_ready(application, allow_seed=True)
        yield
        if db_engine is None:
            engine.dispose()

    app = FastAPI(
        title="EnquiryOS API",
        version="1.0.0",
        description=(
            "EnquiryOS — Enterprise multimodal AI business enquiry intake, "
            "hybrid knowledge RAG, deterministic quotation, and human-approved operations API."
        ),
        lifespan=lifespan,
    )
    app.state.settings = runtime_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.database_ready = False
    app.state.auto_seed = auto_seed

    app.add_middleware(
        CORSMiddleware,
        allow_origins=runtime_settings.cors_origins,
        allow_origin_regex=r"^https://.*\.vercel\.app$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID"],
    )

    @app.middleware("http")
    async def attach_correlation_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        t0 = perf_counter()
        incoming_id = request.headers.get("X-Correlation-ID", "").strip()
        correlation_id = incoming_id or f"req_{uuid.uuid4().hex[:12]}"
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        elapsed_ms = (perf_counter() - t0) * 1000.0
        get_metrics_collector().observe_http_request(
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "correlation_id": _get_correlation_id(request),
                    "details": jsonable_encoder(exc.details),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "correlation_id": _get_correlation_id(request),
                    "details": {"errors": jsonable_encoder(exc.errors())},
                }
            },
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "INVALID_INPUT",
                    "message": str(exc),
                    "correlation_id": _get_correlation_id(request),
                    "details": {},
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "HTTP_ERROR",
                    "message": exc.detail,
                    "correlation_id": _get_correlation_id(request),
                    "details": {},
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        correlation_id = _get_correlation_id(request)
        logging.getLogger(__name__).exception(
            "Unhandled server error [%s]: %s", correlation_id, exc
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"Internal server error ({type(exc).__name__}).",
                    "correlation_id": correlation_id,
                    "details": {},
                }
            },
        )

    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(knowledge_router)
    app.include_router(channels_router)
    app.include_router(workspace_router)
    app.include_router(memory_router)
    app.include_router(evals_router)
    app.include_router(intent_router)
    app.include_router(scalability_router)
    app.include_router(pilot_router)
    app.include_router(metrics_router)
    app.include_router(v1_router)

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        cfg: Settings = app.state.settings
        db_ready = _ensure_database_ready(
            app,
            allow_seed=bool(getattr(app.state, "auto_seed", True)),
        )
        return HealthResponse(
            status="ok",
            module="12",
            model_provider=cfg.model_provider,
            groq_configured=bool(cfg.groq_api_key.strip()),
            database_ready=db_ready,
        )

    @app.get("/v1/prototype/fixtures", response_model=FixturesResponse)
    def get_fixtures() -> FixturesResponse:
        cfg: Settings = app.state.settings
        products = load_catalog(cfg.products_csv_path)
        enquiries_data = json.loads(cfg.enquiries_fixture_path.read_text(encoding="utf-8"))
        return FixturesResponse(products=products, enquiries=enquiries_data)

    @app.post("/v1/prototype/process-enquiry", response_model=EnquiryEvaluationResponse)
    def process_enquiry(
        payload: ProcessEnquiryRequest,
        request: Request,
    ) -> EnquiryEvaluationResponse:
        service = EnquiryPrototypeService(app.state.settings)
        return service.process_enquiry(payload, correlation_id=_get_correlation_id(request))

    @app.post("/v1/prototype/recalculate", response_model=EnquiryEvaluationResponse)
    def recalculate_enquiry(
        payload: RecalculateEnquiryRequest,
        request: Request,
    ) -> EnquiryEvaluationResponse:
        service = EnquiryPrototypeService(app.state.settings)
        return service.recalculate_enquiry(payload, correlation_id=_get_correlation_id(request))

    return app


app = create_app()
