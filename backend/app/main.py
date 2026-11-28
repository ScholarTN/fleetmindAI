import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.ai.knowledge import knowledge_base
from app.api.routes import (
    ai,
    analytics,
    auth,
    dispatch,
    drivers,
    fuel,
    incidents,
    live,
    loads,
    maintenance,
    reports,
    trailers,
    trucks,
)
from app.core.cache import cache
from app.core.config import settings
from app.core.events import manager
from app.core.exceptions import add_exception_handlers
from app.core.logging import logger

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_for_production()
    knowledge_base.load()
    task = None
    if settings.SIMULATION_ENABLED and settings.ENVIRONMENT != "testing":
        from app.services.simulator import run_forever

        task = asyncio.create_task(run_forever())
    logger.info("FleetMind AI %s started (%s)", settings.VERSION, settings.ENVIRONMENT)
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="FleetMind AI",
    version=settings.VERSION,
    description=(
        "Enterprise logistics operations platform with an AI copilot, AI dispatch recommendations, "
        "ETA prediction, predictive maintenance, route optimisation and live fleet tracking."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
add_exception_handlers(app)

for module in (auth, drivers, trucks, trailers, loads, incidents, dispatch, maintenance, fuel, analytics, ai, reports):
    app.include_router(module.router, prefix=API_PREFIX)
app.include_router(auth.users_router, prefix=API_PREFIX)
app.include_router(live.router)


@app.get("/", tags=["System"])
async def root():
    return {"project": settings.APP_NAME, "version": settings.VERSION, "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["System"])
async def health():
    await cache.get("health-probe")
    return {"status": "healthy", "version": settings.VERSION, "cache": cache.backend,
            "live_clients": manager.client_count, "simulation": settings.SIMULATION_ENABLED}
