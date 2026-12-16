from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI

from app.api import health
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.metrics import setup_metrics
from app.core.middleware import RequestIdMiddleware, UnhandledExceptionMiddleware
from app.core.openapi import install_problem_openapi
from app.core.problem_details import register_exception_handlers
from app.db.redis import create_redis
from app.db.session import create_engine, create_session_factory
from app.integrations.captcha.siteverify import create_captcha_verifier
from app.integrations.geo.photon import PhotonGeocoder
from app.integrations.llm.factory import create_embeddings, create_llm
from app.integrations.storage.s3 import S3ObjectStorage
from app.modules.ai import router as ai_router
from app.modules.auth import router as auth_router
from app.modules.availability import router as availability_router
from app.modules.bookings import router as bookings_router
from app.modules.captcha import router as captcha_router
from app.modules.chat import router as chat_router
from app.modules.dashboard import router as dashboard_router
from app.modules.geo import router as geo_router
from app.modules.leads import router as leads_router
from app.modules.mentors import router as mentors_router
from app.modules.notifications import router as notifications_router
from app.modules.reviews import router as reviews_router
from app.modules.session_notes import router as session_notes_router
from app.modules.skills import router as skills_router
from app.modules.users import router as users_router
from app.realtime import router as realtime_router

API_PREFIX = "/api/v1"
EXTERNAL_HTTP_TIMEOUT = httpx.Timeout(3.0)

logger = structlog.stdlib.get_logger(__name__)


def make_lifespan(settings: Settings) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.redis = create_redis(settings)
        app.state.http = httpx.AsyncClient(timeout=EXTERNAL_HTTP_TIMEOUT)
        app.state.geocoder = PhotonGeocoder(app.state.http, settings.geocoder_url)
        app.state.llm = create_llm(settings, app.state.http)
        app.state.embeddings = create_embeddings(settings, app.state.http)
        app.state.captcha = create_captcha_verifier(settings, app.state.http)
        logger.info("startup", app=app.title)
        try:
            yield
        finally:
            await app.state.http.aclose()
            await app.state.redis.aclose()
            await engine.dispose()
            logger.info("shutdown", app=app.title)

    return lifespan


# Run with `uvicorn app.main:create_app --factory`: importing this module has no side effects.
def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=make_lifespan(settings))
    app.state.settings = settings
    app.state.storage = S3ObjectStorage(settings)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(auth_router.router, prefix=API_PREFIX)
    app.include_router(users_router.router, prefix=API_PREFIX)
    app.include_router(skills_router.router, prefix=API_PREFIX)
    app.include_router(mentors_router.router, prefix=API_PREFIX)
    app.include_router(availability_router.router, prefix=API_PREFIX)
    app.include_router(bookings_router.router, prefix=API_PREFIX)
    app.include_router(reviews_router.router, prefix=API_PREFIX)
    app.include_router(session_notes_router.router, prefix=API_PREFIX)
    app.include_router(chat_router.router, prefix=API_PREFIX)
    app.include_router(notifications_router.router, prefix=API_PREFIX)
    app.include_router(realtime_router.router, prefix=API_PREFIX)
    app.include_router(dashboard_router.router, prefix=API_PREFIX)
    app.include_router(ai_router.router, prefix=API_PREFIX)
    app.include_router(geo_router.router, prefix=API_PREFIX)
    app.include_router(captcha_router.router, prefix=API_PREFIX)
    app.include_router(leads_router.router, prefix=API_PREFIX)
    app.include_router(leads_router.admin_router, prefix=API_PREFIX)
    app.include_router(realtime_router.ws_router)
    install_problem_openapi(app)
    # Before our middleware, so it is the innermost one.
    setup_metrics(app)
    # add_middleware wraps: the last one added is the outermost.
    app.add_middleware(UnhandledExceptionMiddleware)
    app.add_middleware(RequestIdMiddleware)
    return app
