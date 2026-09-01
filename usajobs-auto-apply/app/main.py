from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import applications, jobs, profile
from app.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="USAJOBS Auto-Apply Assistant",
    description=(
        "Searches USAJOBS, scores postings against your profile, drafts "
        "tailored resume/cover-letter material, and tracks status. Final "
        "submission on USAJOBS/agency systems is always a manual, "
        "deliberate step by the user."
    ),
    lifespan=lifespan,
)

app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(applications.router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
