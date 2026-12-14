import logging
import secrets
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.errors import AppError, error_body
from app.logging_config import configure_logging
from app.routes import account, ai, auth, dashboard, work

configure_logging()
log = logging.getLogger("app.http")

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_EXEMPT = {
    "/api/v1/auth/login",
    "/api/v1/auth/accept-invite",
    "/api/v1/auth/password-reset/request",
    "/api/v1/auth/password-reset/confirm",
    "/api/v1/health",
}


class RequestIdMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex[:12]
        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id
        status_code = {"value": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_code["value"] = message["status"]
                headers = list(message["headers"])
                headers.append((b"x-request-id", request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)

        method = scope.get("method", "")
        path = scope.get("path", "")
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            log.info("%s %s %s %s", request_id, method, path, status_code["value"])


class CSRFMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = scope.get("method", "GET")
        path = scope.get("path", "")
        if method not in SAFE_METHODS and path not in CSRF_EXEMPT:
            headers = {key.decode("latin1").lower(): value.decode("latin1") for key, value in scope.get("headers", [])}
            cookie_header = headers.get("cookie", "")
            # CSRF applies to cookie-authenticated writes. A request with no session is rejected by the route as 401.
            if _cookie(cookie_header, "aio_session"):
                cookie = _cookie(cookie_header, "aio_csrf")
                header = headers.get("x-csrf-token", "")
                if not cookie or not header or not secrets.compare_digest(cookie, header):
                    response = JSONResponse(status_code=403, content=error_body("csrf", "Missing or invalid CSRF token."))
                    await response(scope, receive, send)
                    return
        await self.app(scope, receive, send)


def _cookie(header: str, name: str) -> str:
    for part in header.split(";"):
        piece = part.strip()
        if piece.startswith(name + "="):
            return piece.split("=", 1)[1]
    return ""


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.app_env == "production" and settings.secret_key in {"", "change-me", "change-me-to-a-long-random-string"}:
        raise RuntimeError("Set SECRET_KEY before running in production.")
    app = FastAPI(title="All-In-One", version="0.1.0", docs_url="/docs" if settings.app_env != "production" else None)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error(_request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status, content=error_body(exc.code, exc.message, exc.fields))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        fields = {}
        for err in exc.errors():
            loc = [str(item) for item in err.get("loc", []) if item not in {"body", "query", "path"}]
            if loc:
                fields[".".join(loc)] = err.get("msg", "Invalid value")
        return JSONResponse(status_code=422, content=error_body("validation_error", "Check the highlighted fields.", fields))

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        codes = {401: "unauthorized", 403: "forbidden", 404: "not_found", 429: "rate_limited"}
        return JSONResponse(status_code=exc.status_code, content=error_body(codes.get(exc.status_code, "error"), str(exc.detail)))

    @app.exception_handler(Exception)
    async def unhandled(_request: Request, exc: Exception):
        log.exception("unhandled error")
        return JSONResponse(status_code=500, content=error_body("internal_error", "Something went wrong."))

    @app.get("/api/v1/health")
    def health():
        return {"ok": True}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(work.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")
    app.include_router(ai.router, prefix="/api/v1")
    app.include_router(account.router, prefix="/api/v1")
    return app


app = create_app()
