"""Точка сборки FastAPI-приложения «НаставникПро»."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .database import init_db
from .deps import base_context, templates
from .routers import admin, api, auth, cabinet, catalog
from .security import add_flash, get_session_data, set_session_cookie

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    init_db()

    app = FastAPI(
        title="НаставникПро — API сервиса подбора репетиторов",
        description="Информационная система подбора репетиторов, планирования занятий и управления учебными заявками.",
        version=config.APP_VERSION,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.middleware("http")
    async def session_and_security_middleware(request: Request, call_next):
        get_session_data(request)
        response = await call_next(request)
        if getattr(request.state, "session_dirty", False):
            set_session_cookie(response, request.state.session_data)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        if request.url.path.startswith("/api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        if exc.status_code == 401:
            add_flash(request, "Пожалуйста, войдите в аккаунт для доступа к разделу.", "info")
            resp = RedirectResponse(url=f"/login?next={request.url.path}", status_code=303)
            set_session_cookie(resp, request.state.session_data)
            return resp
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context=base_context(request, status_code=exc.status_code, message=str(exc.detail)),
            status_code=exc.status_code,
        )

    app.include_router(catalog.router)
    app.include_router(auth.router)
    app.include_router(cabinet.router)
    app.include_router(admin.router)
    app.include_router(api.router, prefix="/api/v1", tags=["REST API v1"])

    return app


app = create_app()
