import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .auth import get_current_user, require_admin
from .database import init_db, list_clusters, update_cluster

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


class ClusterUpdate(BaseModel):
    server_count: int = Field(..., ge=0)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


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
        },
    )