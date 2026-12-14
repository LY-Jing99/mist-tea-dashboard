from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.db.init_db import init_db

logger = logging.getLogger("mist_tea")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MIST TEA Operations Analytics API",
        description=(
            "MIST TEA 连锁奶茶品牌经营分析系统。"
            "P1 仅提供健康检查与元数据接口，业务数据在 P2/P3 接入。"
        ),
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.include_router(api_v1_router, prefix=settings.api_prefix)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                    "details": None,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求参数不合法。",
                    "details": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled API error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务器内部错误。",
                    "details": None,
                }
            },
        )

    assets_dir = settings.frontend_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        index_file = settings.frontend_dir / "index.html"
        if not index_file.exists():
            raise HTTPException(status_code=404, detail="Frontend shell not found.")
        return FileResponse(index_file)

    @app.get("/regions", include_in_schema=False)
    def regions_page():
        page = settings.frontend_dir / "regions.html"
        if not page.exists():
            raise HTTPException(status_code=404, detail="Page not found.")
        return FileResponse(page)

    analysis_file = settings.frontend_dir / "analysis.html"

    @app.get("/stores", include_in_schema=False)
    @app.get("/products", include_in_schema=False)
    @app.get("/channels", include_in_schema=False)
    @app.get("/members", include_in_schema=False)
    @app.get("/finance", include_in_schema=False)
    @app.get("/supply", include_in_schema=False)
    def analysis_page():
        if not analysis_file.exists():
            raise HTTPException(status_code=404, detail="Page not found.")
        return FileResponse(analysis_file)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    return app


app = create_app()
