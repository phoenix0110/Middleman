import logging
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes_dashboard import router as dashboard_router
from .api.routes_leads import router as leads_router
from .api.routes_scraper import router as scraper_router
from .api.routes_settings import router as settings_router
from .api.routes_trades import router as trades_router
from .config import settings
from .db.database import init_db
from .scheduler.jobs import run_all_active_tasks, run_lead_detection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("Database initialized")

    scheduler.add_job(run_all_active_tasks, "interval", hours=4, id="scrape_all")
    scheduler.add_job(run_lead_detection, "interval", hours=1, id="detect_leads")
    scheduler.start()
    logger.info("Scheduler started")

    yield

    scheduler.shutdown()


app = FastAPI(title="Middleman", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)
app.include_router(leads_router)
app.include_router(trades_router)
app.include_router(scraper_router)
app.include_router(settings_router)

dist_path = Path("app/frontend/dist")
if dist_path.exists():
    app.mount("/assets", StaticFiles(directory=dist_path / "assets"), name="assets")

    @app.get("/{path:path}")
    async def serve_spa(path: str):
        from fastapi.responses import FileResponse
        index = dist_path / "index.html"
        if index.exists():
            return FileResponse(index)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.backend.src.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=True,
    )
