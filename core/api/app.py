import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from config.settings import settings
from core.api.routers import dashboard, finance, vault, reminders, currency

def create_app() -> FastAPI:
    app = FastAPI(
        title="Multiple-Service Bot Mini App API",
        version="1.0.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json"
    )

    # CORS sozlamalari
    origins = [o.strip() for o in settings.API_CORS_ORIGINS.split(",") if o.strip()]
    if not origins:
        origins = ["*"]

    is_wildcard = (origins == ["*"])
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=not is_wildcard,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # REST API routerlarini ulash
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(finance.router, prefix="/api")
    app.include_router(vault.router, prefix="/api")
    app.include_router(reminders.router, prefix="/api")
    app.include_router(currency.router, prefix="/api")

    @app.get("/api/health")
    async def health_check():
        return {"status": "ok", "app": "Multiple-Service Bot TMA API"}
    return app

api_app = create_app()
