import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from backend.config import CORS_ORIGINS, IS_PRODUCTION
from backend.core.db_manager import init_db
from backend.core.ml_engine import ensure_ml_bundle
from backend.core.preprocessing import ensure_demo_secondary_dataset
from backend.limiter import limiter
from backend.routers import ai, auth, datasets, fleet, ml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
logger = logging.getLogger("fleet_os.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_demo_secondary_dataset()
    ensure_ml_bundle()
    yield


app = FastAPI(
    title="Fleet Vehicle Telematics Analyzer // 3D Spatial Command OS API",
    version="3.9.0",
    lifespan=lifespan,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if request.url.path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def safe_unhandled_exception(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

app.include_router(auth.router)
app.include_router(fleet.router)
app.include_router(datasets.router)
app.include_router(ml.router)
app.include_router(ai.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "SQLite3 + FastAPI"}
