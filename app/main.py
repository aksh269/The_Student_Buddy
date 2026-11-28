from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import auth_router, user_router
from app.api.document_routes import document_router
from app.api.routes import router
from app.db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite database and seed default admin on startup
    init_db()
    yield


def create_app() -> FastAPI:
    # Build the FastAPI application and register the routers.
    app = FastAPI(title="StudentBuddy", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Core chat & events
    app.include_router(router)
    # Auth & RBAC
    app.include_router(auth_router, prefix="/api")
    app.include_router(user_router, prefix="/api")
    # Admin Vector DB & Document Management
    app.include_router(document_router, prefix="/api")

    return app


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=False)
