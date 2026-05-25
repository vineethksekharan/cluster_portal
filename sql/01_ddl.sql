-- Reference DDL for the Cluster Portal schema (PostgreSQL).
-- The application creates this schema at runtime via the SQLAlchemy ORM
-- (see app/models.py); this script mirrors that model and is included
-- to satisfy the assignment requirement for an explicit DDL script.

-- ---------------------------------------------------------------------------
-- Cluster: logical cluster (Amazon, Michigan, Rhino, Tahoe, ...)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cluster (
    cluster_id    SERIAL       PRIMARY KEY,
    cluster_name  VARCHAR(100) NOT NULL UNIQUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- App user: portal login identities (passwords stored as bcrypt hashes)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS app_user (
    user_id        SERIAL       PRIMARY KEY,
    username       VARCHAR(100) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Profile: role/permission group (Admin, ReadOnly, ...)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS profile (
    profile_id    SERIAL       PRIMARY KEY,
    profile_name  VARCHAR(100) NOT NULL UNIQUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- User <-> Profile mapping (many-to-many)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_profile (
    profile_id  INTEGER     NOT NULL REFERENCES profile(profile_id)  ON DELETE CASCADE,
    user_id     INTEGER     NOT NULL REFERENCES app_user(user_id)    ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_id, user_id)
);

-- ---------------------------------------------------------------------------
-- Cluster node count: one row per cluster today.
-- A separate node table can be introduced later by adding a node_id
-- column and changing the primary key without breaking this shape.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cluster_node (
    cluster_id            INTEGER     PRIMARY KEY REFERENCES cluster(cluster_id) ON DELETE CASCADE,
    node_count            INTEGER     NOT NULL DEFAULT 0,
    last_updated_user_id  INTEGER     REFERENCES app_user(user_id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_cluster_node_count_range CHECK (node_count >= 0 AND node_count <= 1000000)
);

-- ---------------------------------------------------------------------------
-- Audit log: one row per user-initiated change to cluster_node.node_count.
-- Seed-time inserts are intentionally not recorded here (the cluster_node
-- row's own created_at captures the initial state).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cluster_node_history (
    history_id         SERIAL       PRIMARY KEY,
    cluster_id         INTEGER      NOT NULL REFERENCES cluster(cluster_id) ON DELETE CASCADE,
    previous_count     INTEGER,
    new_count          INTEGER      NOT NULL,
    edited_by_user_id  INTEGER      REFERENCES app_user(user_id) ON DELETE SET NULL,
    edited_at          TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_cluster_node_history_cluster_id ON cluster_node_history (cluster_id);
CREATE INDEX IF NOT EXISTS ix_cluster_node_history_edited_at  ON cluster_node_history (edited_at);
