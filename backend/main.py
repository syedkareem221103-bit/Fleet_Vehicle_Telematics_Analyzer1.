from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.core.db_manager import init_db
from backend.core.preprocessing import ensure_demo_secondary_dataset
from backend.routers import auth, datasets, fleet


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_demo_secondary_dataset()
    yield


app = FastAPI(
    title="Fleet Vehicle Telematics Analyzer // 3D Spatial Command OS API",
    version="3.9.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

app.include_router(auth.router)
app.include_router(fleet.router)
app.include_router(datasets.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "SQLite3 + FastAPI"}
