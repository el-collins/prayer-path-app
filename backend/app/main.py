from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.accounts import router as accounts_router
from app.api.v1.documents import router as documents_router
from app.api.v1.health import router as health_router
from app.api.v1.library import router as library_router
from app.api.v1.programmes import router as programmes_router
from app.api.v1.review import router as review_router
from app.core.config import Settings, get_settings
from app.services.storage import InvalidUpload, StorageUnavailable


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()
    application = FastAPI(title=config.app_name, version="0.1.0")
    application.dependency_overrides[get_settings] = lambda: config
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET", "PATCH", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.include_router(health_router, prefix=config.api_v1_prefix)
    application.include_router(accounts_router, prefix=config.api_v1_prefix)
    application.include_router(library_router, prefix=config.api_v1_prefix)
    application.include_router(documents_router, prefix=config.api_v1_prefix)
    application.include_router(review_router, prefix=config.api_v1_prefix)
    application.include_router(programmes_router, prefix=config.api_v1_prefix)

    @application.exception_handler(StorageUnavailable)
    async def storage_unavailable(request: Request, error: StorageUnavailable) -> JSONResponse:
        return JSONResponse(
            {"detail": "Document storage is unavailable. Check R2 configuration and retry."},
            status_code=503,
        )

    @application.exception_handler(InvalidUpload)
    async def invalid_upload(request: Request, error: InvalidUpload) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=422)

    @application.middleware("http")
    async def prevent_account_caching(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        if request.url.path.startswith(config.api_v1_prefix + "/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(SQLAlchemyError)
    async def database_unavailable(request: Request, error: SQLAlchemyError) -> JSONResponse:
        return JSONResponse(
            {"detail": "The database is unavailable. Please try again later."},
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )

    return application


app = create_app()
