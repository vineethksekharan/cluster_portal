import logging
import time
from datetime import datetime, timezone

import bcrypt
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from .config import settings
from .constants import DEFAULT_CLUSTERS, PROFILE_ADMIN, PROFILE_READONLY
from .models import (
    AppUser,
    Base,
    Cluster,
    ClusterNode,
    ClusterNodeHistory,
    Profile,
    UserProfile,
)

logger = logging.getLogger("cluster_portal.db")


connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine)


def get_db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def ping_db() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


def _hash_password(plaintext: str) -> str:
    return bcrypt.hashpw(plaintext.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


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


def _seed_profiles(session) -> dict[str, Profile]:
    by_name = {p.profile_name: p for p in session.query(Profile).all()}

    for name in (PROFILE_ADMIN, PROFILE_READONLY):
        if name not in by_name:
            profile = Profile(profile_name=name)
            session.add(profile)
            by_name[name] = profile

    session.flush()
    return by_name


def _seed_users(session, profiles: dict[str, Profile]) -> None:
    existing = {u.username for u in session.query(AppUser.username).all()}

    for username, user in settings.users.items():
        if username in existing:
            continue

        db_user = AppUser(
            username=username,
            password_hash=_hash_password(user["password"]),
        )
        session.add(db_user)
        session.flush()

        profile = profiles.get(user.get("profile"))
        if profile is not None:
            session.add(
                UserProfile(profile_id=profile.profile_id, user_id=db_user.user_id)
            )


def _seed_clusters(session) -> None:
    existing = {c.cluster_name: c for c in session.query(Cluster).all()}
    now = datetime.now(timezone.utc)

    for name, count in DEFAULT_CLUSTERS.items():
        cluster = existing.get(name)
        if cluster is None:
            cluster = Cluster(cluster_name=name, created_at=now, updated_at=now)
            session.add(cluster)
            session.flush()

        if cluster.node is None:
            session.add(
                ClusterNode(
                    cluster_id=cluster.cluster_id,
                    node_count=count,
                    created_at=now,
                    updated_at=now,
                )
            )


def init_db():
    _create_schema_with_retry()

    session = SessionLocal()
    try:
        profiles = _seed_profiles(session)
        _seed_users(session, profiles)
        _seed_clusters(session)
        session.commit()
        logger.info("Database initialised and seed data ensured")
    finally:
        session.close()


def list_clusters():
    session = SessionLocal()

    try:
        rows = (
            session.query(Cluster, ClusterNode)
            .outerjoin(ClusterNode, ClusterNode.cluster_id == Cluster.cluster_id)
            .order_by(Cluster.cluster_name)
            .all()
        )

        return [_serialise(cluster, node) for cluster, node in rows]

    finally:
        session.close()


def update_cluster(cluster_id: int, server_count: int, username: str | None = None):
    session = SessionLocal()

    try:
        cluster = session.get(Cluster, cluster_id)
        if cluster is None:
            return None

        node = session.get(ClusterNode, cluster_id)
        now = datetime.now(timezone.utc)

        user_id = None
        if username is not None:
            user_id = (
                session.query(AppUser.user_id)
                .filter(AppUser.username == username)
                .scalar()
            )

        previous_count = node.node_count if node is not None else None

        if node is None:
            node = ClusterNode(
                cluster_id=cluster_id,
                node_count=server_count,
                last_updated_user_id=user_id,
                created_at=now,
                updated_at=now,
            )
            session.add(node)
        else:
            node.node_count = server_count
            node.last_updated_user_id = user_id
            node.updated_at = now

        cluster.updated_at = now

        session.add(
            ClusterNodeHistory(
                cluster_id=cluster_id,
                previous_count=previous_count,
                new_count=server_count,
                edited_by_user_id=user_id,
                edited_at=now,
            )
        )

        session.commit()
        session.refresh(cluster)
        session.refresh(node)

        return _serialise(cluster, node)

    finally:
        session.close()


def _serialise(cluster: Cluster, node: ClusterNode | None) -> dict:
    return {
        "id": cluster.cluster_id,
        "name": cluster.cluster_name,
        "server_count": node.node_count if node is not None else 0,
        "updated_at": (node.updated_at if node is not None else cluster.updated_at).isoformat(),
    }
