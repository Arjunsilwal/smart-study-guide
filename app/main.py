from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.jobs import router as jobs_router
from app.db.session import init_db
from app.graph.runtime import runtime

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(start_graph: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if start_graph:
            runtime.start()
        yield
        if start_graph:
            runtime.stop()

    init_db()
    app = FastAPI(
        title="Smart Study Guide",
        summary="Turn raw technical notes into a reviewed study guide.",
        lifespan=lifespan,
    )
    app.include_router(auth_router, prefix="/auth", tags=["auth"])
    app.include_router(documents_router, prefix="/documents", tags=["documents"])
    app.include_router(jobs_router, prefix="/jobs", tags=["jobs"])
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def home() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
