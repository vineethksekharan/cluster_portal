import logging
import time
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from .config import settings
from .constants import DEFAULT_CLUSTERS
from .models import Base, Cluster

logger = logging.getLogger("cluster_portal.db")


connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(bind=engine)


def _create_schema_with_retry(attempts: int = 10, delay: float = 2.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == attempts:
                raise
            logger.warning(
                "Database not ready (attempt %d/%d), retrying in %ss",
                attempt, attempts, delay,
            )
            time.sleep(delay)


def init_db():
    _create_schema_with_retry()

    session = SessionLocal()

    try:
        if session.query(Cluster).count() == 0:
            now = datetime.now(timezone.utc)

            session.add_all(
                [
                    Cluster(name=name, server_count=count, updated_at=now)
                    for name, count in DEFAULT_CLUSTERS.items()
                ]
            )

            session.commit()
            logger.info("Seeded %d default clusters", len(DEFAULT_CLUSTERS))

    finally:
        session.close()


def list_clusters():
    session = SessionLocal()

    try:
        rows = session.query(Cluster).order_by(Cluster.name).all()

        return [
            {
                "id": row.id,
                "name": row.name,
                "server_count": row.server_count,
                "updated_at": row.updated_at.isoformat(),
            }
            for row in rows
        ]

    finally:
        session.close()


def update_cluster(cluster_id: int, server_count: int):
    session = SessionLocal()

    try:
        cluster = session.get(Cluster, cluster_id)

        if not cluster:
            return None

        cluster.server_count = server_count
        cluster.updated_at = datetime.now(timezone.utc)

        session.commit()
        session.refresh(cluster)

        return {
            "id": cluster.id,
            "name": cluster.name,
            "server_count": cluster.server_count,
            "updated_at": cluster.updated_at.isoformat(),
        }

    finally:
        session.close()
