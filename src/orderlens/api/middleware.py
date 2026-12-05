"""Custom middleware for request ID, structured logging, error recovery, and rate limiting."""

import logging
import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("orderlens.api")


class RequestIdAndLoggingMiddleware(BaseHTTPMiddleware):
    """Generates X-Request-ID, tracks response duration, and logs requests."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        request.state.request_id = req_id
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception as exc:
            duration = (time.perf_counter() - start_time) * 1000.0
            logger.exception("Unhandled server error [%s] %s: %s", req_id, request.url.path, exc)
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "detail": str(exc),
                    "request_id": req_id,
                },
                headers={"x-request-id": req_id},
            )

        duration = (time.perf_counter() - start_time) * 1000.0
        response.headers["x-request-id"] = req_id

        # Skip logging noisy static assets or health checks if desired, but keep API calls logged
        if not request.url.path.startswith("/static/"):
            logger.info(
                "%s %s -> %d (%.2f ms) [%s]",
                request.method,
                request.url.path,
                response.status_code,
                duration,
                req_id,
            )

        return response


class SimpleRateLimiterMiddleware(BaseHTTPMiddleware):
    """In-memory rate limiter per IP address to prevent request flooding."""

    def __init__(
        self,
        app: Any,
        requests_limit: int = 120,
        window_seconds: int = 60,
    ) -> None:
        super().__init__(app)
        self.requests_limit = requests_limit
        self.window_seconds = window_seconds
        self.client_requests: dict[str, list[float]] = defaultdict(list)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Exclude static UI and health checks from rate limits
        path = request.url.path
        if path == "/healthz" or path.startswith("/static/") or path == "/":
            return await call_next(request)

        client_ip = request.client.host if request.client else "127.0.0.1"
        now = time.time()
        window_start = now - self.window_seconds

        # Prune old timestamps
        timestamps = [t for t in self.client_requests[client_ip] if t > window_start]
        if len(timestamps) >= self.requests_limit:
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too Many Requests",
                    "detail": f"Rate limit exceeded: {self.requests_limit} requests per {self.window_seconds}s.",
                },
            )

        timestamps.append(now)
        self.client_requests[client_ip] = timestamps

        return await call_next(request)
