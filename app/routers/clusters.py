from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Cluster
from ..schemas import ClusterCreate, ClusterRead

router = APIRouter(prefix="/clusters", tags=["v1:clusters"])


@router.get("", response_model=list[ClusterRead])
def list_clusters(db: Session = Depends(get_db)):
    return db.query(Cluster).order_by(Cluster.cluster_name).all()


@router.get("/{cluster_id}", response_model=ClusterRead)
def get_cluster(cluster_id: int, db: Session = Depends(get_db)):
    cluster = db.get(Cluster, cluster_id)
    if cluster is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cluster not found")
    return cluster


@router.post("", response_model=ClusterRead, status_code=status.HTTP_201_CREATED)
def create_cluster(payload: ClusterCreate, db: Session = Depends(get_db)):
    cluster = Cluster(cluster_name=payload.cluster_name)
    db.add(cluster)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cluster '{payload.cluster_name}' already exists",
        )
    db.refresh(cluster)
    return cluster


@router.delete("/{cluster_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cluster(cluster_id: int, db: Session = Depends(get_db)):
    cluster = db.get(Cluster, cluster_id)
    if cluster is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cluster not found")
    db.delete(cluster)
    db.commit()
