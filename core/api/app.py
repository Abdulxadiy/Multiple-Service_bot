from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from config.settings import settings
from core.api.routers import dashboard, finance, vault, reminders, currency

def create_app() -> FastAPI:
    is_dev = settings.ENVIRONMENT == "development"
    app = FastAPI(
        title="Multiple-Service Bot Mini App API",
        version="1.0.0",
        # Productionda API hujjatlari yopiq (hujum yuzasini kamaytirish)
        docs_url="/api/docs" if is_dev else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if is_dev else None,
    )

    # CORS: Mini App API bilan bir domendan ochiladi, shuning uchun default holatda CORS o'chiq.
    # Boshqa domendan (masalan, lokal Vite dev server) kerak bo'lsa API_CORS_ORIGINS ga yozing.
    origins = [o.strip() for o in settings.API_CORS_ORIGINS.split(",") if o.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "X-Telegram-Init-Data", "X-Vault-Token", "Authorization"],
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/"):
            # API javoblari (parollar) brauzer keshida saqlanmasin
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # REST API routerlarini ulash
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(finance.router, prefix="/api")
    app.include_router(vault.router, prefix="/api")
    app.include_router(reminders.router, prefix="/api")
    app.include_router(currency.router, prefix="/api")

    @app.get("/api/health")
    async def health_check():
        return {"status": "ok", "app": "Multiple-Service Bot TMA API"}

    # Frontend statik fayllari (webapp/dist mavjud bo'lganda)
    dist_dir = (Path(__file__).resolve().parent.parent.parent / "webapp" / "dist").resolve()
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            # Noma'lum /api/... yo'llari SPA emas, 404 qaytarsin
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="Not Found")
            # XAVFSIZLIK: path traversal (../) himoyasi — faqat dist papkasi ichidagi fayllar
            try:
                file_path = (dist_dir / full_path).resolve()
            except (OSError, ValueError):
                return FileResponse(dist_dir / "index.html")
            if file_path.is_file() and file_path.is_relative_to(dist_dir):
                return FileResponse(file_path)
            return FileResponse(dist_dir / "index.html")

    return app

api_app = create_app()
