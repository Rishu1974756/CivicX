from contextlib import asynccontextmanager
import logging
import threading
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.authorities import router as authorities_router
from app.api.complaints import router as complaints_router
from app.api.integrations import router as integrations_router
from app.api.notifications import router as notifications_router
from app.api.tracking import router as tracking_router
from app.authority.authority_resolver import AuthorityResolver
from app.authority.registry import build_default_registry
from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.exceptions import AppError, configure_logging
from app.core.rate_limit import SlidingWindowRateLimiter
from app.database.mongodb import MongoRepository
from app.services.cloudinary_service import purge_stale_staging_files


logger = logging.getLogger(__name__)


def _build_rag_retriever(settings: Settings):
    """Create lazy LangChain/ChromaDB retriever without eagerly loading ONNX weights at startup."""
    try:
        from app.rag.retriever import AuthorityRagRetriever

        return AuthorityRagRetriever(settings=settings)
    except ImportError as exc:
        logger.info("RAG dependencies not initialized yet (%s); running with fallback context.", exc)
        return None


def create_app(
    settings_override: Optional[Settings] = None,
    repo_override: Optional[MongoRepository] = None,
    rag_retriever_override=None,
) -> FastAPI:
    """Application factory enabling isolated unit/integration tests and memory-efficient production startup."""
    configure_logging()
    settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        for cfg_warn in settings.validate_runtime_config():
            logger.warning("Startup config warning: %s", cfg_warn)
        app.state.repo = repo_override or MongoRepository(settings=settings)
        app.state.registry = build_default_registry()
        app.state.resolver = AuthorityResolver(app.state.registry)
        app.state.rate_limiter = SlidingWindowRateLimiter()
        app.state.staging_dir = PROJECT_ROOT / "backend" / ".staging"
        app.state.staging_dir.mkdir(parents=True, exist_ok=True)
        swept = purge_stale_staging_files(app.state.staging_dir, max_age_seconds=settings.STAGING_TTL_SECONDS)
        if swept:
            logger.info("Removed %d expired temporary staging image(s).", swept)

        is_test_env = getattr(settings, "APP_ENV", "development").lower() == "test"

        def _run_startup_migrations() -> None:
            try:
                if hasattr(app.state.repo, "run_migrations"):
                    mig_summary = app.state.repo.run_migrations()
                    if mig_summary.get("executed"):
                        logger.info("MongoDB migrations applied: %s", mig_summary["executed"])
            except Exception as exc:
                logger.warning("Startup DB migration deferred (%s); service will report status on /health.", type(exc).__name__)

        if repo_override is not None or is_test_env:
            _run_startup_migrations()
        elif settings.MONGODB_URI.strip():
            threading.Thread(target=_run_startup_migrations, name="civicx-db-migrations", daemon=True).start()

        app.state.rag_retriever = (
            rag_retriever_override if rag_retriever_override is not None else _build_rag_retriever(settings)
        )
        if (
            rag_retriever_override is None
            and app.state.rag_retriever is not None
            and not is_test_env
            and bool(getattr(settings, "RAG_WARMUP_ON_STARTUP", False))
            and hasattr(app.state.rag_retriever, "warmup")
        ):
            def _bg_warmup() -> None:
                try:
                    doc_count = app.state.rag_retriever.warmup()
                    logger.info("Preloaded ONNX embeddings + ChromaDB knowledge store (%d chunks).", doc_count)
                except Exception as exc:
                    logger.warning("RAG startup warmup skipped (%s); will initialize lazily.", type(exc).__name__)

            threading.Thread(target=_bg_warmup, name="civicx-rag-warmup", daemon=True).start()

        monitor = None
        if settings.GMAIL_MONITORING_ENABLED and settings.has_gmail_config:
            from app.agents.gmail_tracking_agent import GmailBackgroundMonitor

            monitor = GmailBackgroundMonitor(settings=settings, repo=app.state.repo)
            app.state.gmail_monitor = monitor
            if monitor.start():
                logger.info(
                    "Periodic Gmail tracking monitor started (interval=%ss, mode=%s).",
                    settings.effective_gmail_poll_interval_seconds,
                    settings.app_mode,
                )
        else:
            app.state.gmail_monitor = None

        try:
            yield
        finally:
            if monitor is not None:
                monitor.stop()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    if settings_override is not None:
        app.dependency_overrides[get_settings] = lambda: settings_override

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.get("/healthz", tags=["Health"])
    def liveness_probe():
        """Ultra-lightweight zero-DB liveness probe for Render health checks."""
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
        }

    @app.get("/health", tags=["Health"])
    def healthcheck(request: Request, verify_rw: bool = False, deep: bool = False):
        repo: MongoRepository = request.app.state.repo
        if not verify_rw and not deep and hasattr(repo, "fast_health_check"):
            db_report = repo.fast_health_check()
        else:
            db_report = repo.health_check(include_rw_test=verify_rw)
        db_ok = bool(db_report.get("connected"))
        rag_obj = getattr(request.app.state, "rag_retriever", None)
        monitor_obj = getattr(request.app.state, "gmail_monitor", None)
        return {
            "status": "ok" if db_ok else "degraded",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "services": {
                "database": db_report,
                "app_mode": "demo" if settings.is_demo_mode else "production",
                "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
                "groq_configured": bool(settings.GROQ_API_KEY.strip()),
                "cloudinary_configured": settings.has_cloudinary_config,
                "swachhata_configured": settings.has_swachhata_config,
                "gmail_configured": settings.has_gmail_config,
                "gmail_monitoring_active": bool(monitor_obj and getattr(monitor_obj, "is_running", lambda: False)()),
                "demo_email_configured": settings.has_demo_email_config,
                "rag_ready": bool(rag_obj and getattr(rag_obj, "is_ready", lambda: False)()),
            },
            "authorities_loaded": len(request.app.state.registry.list_adapters()),
        }

    app.include_router(auth_router)
    app.include_router(authorities_router)
    app.include_router(integrations_router)
    app.include_router(complaints_router)
    app.include_router(tracking_router)
    app.include_router(notifications_router)
    return app


app = create_app()
