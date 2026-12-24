"""Request IDs, access logging, security headers and last-resort error handling.

Pure ASGI (not ``BaseHTTPMiddleware``) so streamed responses are never buffered.
"""

import logging
import re
import time
import traceback
import uuid

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings

access_logger = logging.getLogger("app.access")
error_logger = logging.getLogger("app.errors")

_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


def _request_id(scope: Scope) -> str:
    for name, value in scope.get("headers", []):
        if name == b"x-request-id":
            candidate = value.decode("latin-1")
            if _VALID_REQUEST_ID.match(candidate):
                return candidate
    return uuid.uuid4().hex[:16]


def _route_template(scope: Scope) -> str:
    """The route pattern (``/businesses/{business_id}``), never the concrete URL,
    so ids, slugs and tokens in paths cannot leak into logs."""
    route = scope.get("route")
    return getattr(route, "path", None) or "unmatched"


def _security_headers(scope: Scope) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cache-Control": "no-store",
    }
    if not scope.get("path", "").startswith(_DOC_PATHS):  # the docs UI needs scripts
        headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if get_settings().is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers


def unhandled_error_response(scope: Scope, exc: Exception) -> JSONResponse:
    """Generic 500. Logs the exception type and stack frames only: exception
    messages (notably SQLAlchemy's) can contain bound parameters, i.e. user data."""
    request_id = scope.get("request_id")
    frames = "".join(traceback.format_tb(exc.__traceback__))
    error_logger.error(
        "Unhandled %s on %s [%s]\n%s", type(exc).__name__, _route_template(scope), request_id, frames
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": request_id},
    )


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _request_id(scope)
        scope["request_id"] = request_id
        started = time.perf_counter()
        status = {"code": 500, "started": False}

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                status["started"] = True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                for name, value in _security_headers(scope).items():
                    if name not in headers:
                        headers[name] = value
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_with_headers)
            except Exception as exc:
                if status["started"]:
                    # Too late to change the response (e.g. mid-stream): log and let the server close it.
                    error_logger.error(
                        "Unhandled %s after the response started on %s [%s]",
                        type(exc).__name__, _route_template(scope), request_id,
                    )
                    raise
                # Answer here, inside this middleware, so the error response carries the
                # same request id and security headers as every other response.
                await unhandled_error_response(scope, exc)(scope, receive, send_with_headers)
        finally:
            access_logger.info(
                "%s %s -> %s in %.0f ms [%s]",
                scope["method"],
                _route_template(scope),
                status["code"],
                (time.perf_counter() - started) * 1000,
                request_id,
            )
