from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import declarative_base, relationship

from .constants import MAX_NODE_COUNT

Base = declarative_base()


class Cluster(Base):
    __tablename__ = "cluster"

    cluster_id = Column(Integer, primary_key=True, autoincrement=True)
    cluster_name = Column(String(100), unique=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    node = relationship(
        "ClusterNode",
        back_populates="cluster",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ClusterNode(Base):
    __tablename__ = "cluster_node"
    __table_args__ = (
        CheckConstraint(
            f"node_count >= 0 AND node_count <= {MAX_NODE_COUNT}",
            name="ck_cluster_node_count_range",
        ),
    )

    cluster_id = Column(
        Integer,
        ForeignKey("cluster.cluster_id", ondelete="CASCADE"),
        primary_key=True,
    )
    node_count = Column(Integer, nullable=False, server_default="0")
    last_updated_user_id = Column(
        Integer,
        ForeignKey("app_user.user_id"),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    cluster = relationship("Cluster", back_populates="node")
    last_updated_user = relationship("AppUser")


class AppUser(Base):
    __tablename__ = "app_user"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    profiles = relationship(
        "Profile",
        secondary="user_profile",
        back_populates="users",
    )


class Profile(Base):
    __tablename__ = "profile"

    profile_id = Column(Integer, primary_key=True, autoincrement=True)
    profile_name = Column(String(100), unique=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    users = relationship(
        "AppUser",
        secondary="user_profile",
        back_populates="profiles",
    )


class ClusterNodeHistory(Base):
    __tablename__ = "cluster_node_history"

    history_id = Column(Integer, primary_key=True, autoincrement=True)
    cluster_id = Column(
        Integer,
        ForeignKey("cluster.cluster_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_count = Column(Integer, nullable=True)
    new_count = Column(Integer, nullable=False)
    edited_by_user_id = Column(
        Integer,
        ForeignKey("app_user.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    edited_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    cluster = relationship("Cluster")
    edited_by_user = relationship("AppUser")


class UserProfile(Base):
    __tablename__ = "user_profile"

    profile_id = Column(
        Integer,
        ForeignKey("profile.profile_id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("app_user.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
