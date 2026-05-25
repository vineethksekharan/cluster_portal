import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError

from .auth import get_current_user, require_admin
from .constants import MAX_NODE_COUNT
from .database import init_db, list_clusters, ping_db, update_cluster
from .routers import app_users, cluster_nodes, clusters, profiles, user_profiles

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("cluster_portal")

BASE_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting Cluster Portal")
    init_db()
    yield


app = FastAPI(
    title="Cluster Portal",
    lifespan=lifespan,
)


_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self' https://cdn.tailwindcss.com 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "frame-ancestors 'none'"
    ),
}


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    for header, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


for _v1_router in (
    clusters.router,
    cluster_nodes.router,
    app_users.router,
    profiles.router,
    user_profiles.router,
):
    app.include_router(
        _v1_router,
        prefix="/api/v1",
        dependencies=[Depends(require_admin)],
    )


class ClusterUpdate(BaseModel):
    server_count: int = Field(..., ge=0, le=MAX_NODE_COUNT)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/healthz/db")
def healthz_db():
    if ping_db():
        return {"status": "ok"}
    return JSONResponse(
        status_code=503,
        content={"status": "db_unavailable"},
    )


_DB_DOWN_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Service unavailable</title>
<style>body{font-family:system-ui,sans-serif;margin:0;display:flex;align-items:center;
justify-content:center;height:100vh;background:#0f172a;color:#e2e8f0}
.card{max-width:480px;padding:2rem;background:#1e293b;border-radius:8px;
border:1px solid #334155;text-align:center}
h1{margin:0 0 .5rem;font-size:1.25rem}p{margin:.25rem 0;color:#94a3b8}</style></head>
<body><div class="card"><h1>Database is currently unreachable</h1>
<p>The portal can't reach its database right now. Please refresh in a moment.</p></div></body></html>"""


@app.exception_handler(OperationalError)
async def _operational_error_handler(request: Request, exc: OperationalError):
    logger.warning("Database unavailable for %s %s", request.method, request.url.path)

    if request.url.path.startswith("/api/"):
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database is currently unreachable. Please try again shortly.",
            },
        )
    return HTMLResponse(content=_DB_DOWN_HTML, status_code=503)


@app.get("/api/me")
def api_me(user: dict = Depends(get_current_user)):
    return user


@app.get("/api/clusters")
def api_clusters(user: dict = Depends(get_current_user)):
    return list_clusters()


@app.put("/api/clusters/{cluster_id}")
def api_update_cluster(
    cluster_id: int,
    payload: ClusterUpdate,
    user: dict = Depends(require_admin),
):
    cluster = update_cluster(
        cluster_id,
        payload.server_count,
        username=user["username"],
    )

    if not cluster:
        raise HTTPException(
            status_code=404,
            detail="Cluster not found",
        )

    logger.info(
        "Cluster %s set to %s servers by %s",
        cluster_id, payload.server_count, user["username"],
    )
    return cluster


@app.get("/", response_class=HTMLResponse)
def portal(
    request: Request,
    user: dict = Depends(get_current_user),
):
    clusters = list_clusters()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": user,
            "clusters": clusters,
            "total_nodes": sum(
                c["server_count"]
                for c in clusters
            ),
            "max_node_count": MAX_NODE_COUNT,
        },
    )