"""Stars & Pines V2 — FastAPI application entry point."""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.db import init_db
from api.routes import router
from api.repositories.staff import StaffRepository
from api.security import verify_staff_token


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    try:
        init_db()
        print("Stars & Pines V2 — Database initialized")
    except Exception as e:
        print(f"Stars & Pines V2 — Database init failed: {e}")
        raise
    yield
    print("Stars & Pines V2 — Shutting down")


app = FastAPI(
    title="Stars & Pines V2",
    description="Local-first hospitality operations system",
    version="2.0.0",
    lifespan=lifespan,
)


def _public_api_request(request: Request) -> bool:
    path, method = request.url.path, request.method
    if path == "/api/staff/login" and method == "POST":
        return True
    if path == "/api/portal/validate" and method == "GET":
        return True
    if path.startswith("/api/portal/"):
        return True  # Each guest write/read endpoint verifies and scopes its portal token.
    if path in {"/api/menu", "/api/menu/available", "/api/places", "/api/perool/categories", "/api/perool/products", "/api/staff/contacts"} and method == "GET":
        return True
    if path == "/api/orders" and method == "POST":
        return True  # cafe orders are public; room orders require a bound portal token.
    if path.startswith("/api/cafe/orders/") and method == "GET":
        return True  # unguessable cafe order ID is the status lookup capability.
    return False


@app.middleware("http")
async def require_staff_for_operations(request: Request, call_next):
    if request.url.path.startswith("/api/") and not _public_api_request(request):
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.lower().startswith("bearer ") else ""
        staff_id = verify_staff_token(token) if token else None
        staff = StaffRepository.get_by_id(staff_id) if staff_id else None
        if not staff:
            return JSONResponse({"detail": "Staff authentication required"}, status_code=401)
        request.state.staff_id = staff_id
        request.state.staff_name = staff["name"]
    return await call_next(request)

# The apps are served from the API's origin; cross-origin access is disabled by
# default. Deployments that need it must enumerate trusted origins explicitly.
cors_origins = [origin.strip() for origin in os.environ.get("SP_CORS_ORIGINS", "").split(",") if origin.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )


def mount_if_exists(path: str, directory: str, name: str):
    """Mount a static directory only if it exists, to avoid startup crashes."""
    full_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), directory)
    if os.path.isdir(full_path):
        app.mount(path, StaticFiles(directory=directory, html=True), name=name)
        print(f"  Mounted {path} -> {directory}/")
    else:
        print(f"  WARNING: {directory}/ not found, skipping {path}")


# Mount static files for the frontend apps
mount_if_exists("/guest-entry", "guest-entry", "guest-entry")
mount_if_exists("/guest-portal", "guest-portal", "guest-portal")
mount_if_exists("/family-app", "family-app", "family-app")
mount_if_exists("/cafe", "cafe-app", "cafe-app")
mount_if_exists("/dashboard", "dashboard", "dashboard")
mount_if_exists("/shared", "shared", "shared")


@app.middleware("http")
async def add_cache_control(request: Request, call_next):
    """No-cache for HTML pages, cache for static assets."""
    response = await call_next(request)
    path = request.url.path
    if path.endswith(".html") or (path.endswith("/") and not path.startswith("/api")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    elif path.endswith(".js") or path.endswith(".css"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    return response


# Include API routes
app.include_router(router)


@app.get("/health")
def health_check():
    """Health check — confirms API and database are running."""
    from api.db import get_db
    with get_db() as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    return {
        "status": "ok",
        "database": "connected",
        "tables": [row["name"] for row in tables],
    }
