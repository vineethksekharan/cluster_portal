from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ClusterNode, ClusterNodeHistory
from ..schemas import ClusterNodeHistoryRead, ClusterNodeRead

router = APIRouter(prefix="/cluster-nodes", tags=["v1:cluster-nodes"])


@router.get("", response_model=list[ClusterNodeRead])
def list_cluster_nodes(db: Session = Depends(get_db)):
    return db.query(ClusterNode).order_by(ClusterNode.cluster_id).all()


@router.get("/{cluster_id}", response_model=ClusterNodeRead)
def get_cluster_node(cluster_id: int, db: Session = Depends(get_db)):
    node = db.get(ClusterNode, cluster_id)
    if node is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cluster node not found")
    return node


@router.get(
    "/{cluster_id}/history",
    response_model=list[ClusterNodeHistoryRead],
)
def get_cluster_node_history(cluster_id: int, db: Session = Depends(get_db)):
    return (
        db.query(ClusterNodeHistory)
        .filter(ClusterNodeHistory.cluster_id == cluster_id)
        .order_by(ClusterNodeHistory.edited_at.desc())
        .all()
    )
