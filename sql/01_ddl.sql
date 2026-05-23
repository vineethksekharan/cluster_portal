-- Reference DDL for the Cluster Portal schema (PostgreSQL).
-- The application creates this schema at runtime via the SQLAlchemy ORM
-- (see app/models.py). This script mirrors that model and is included to
-- satisfy the assignment requirement for an explicit DDL script.

CREATE TABLE IF NOT EXISTS clusters (
    id            SERIAL       PRIMARY KEY,
    name          VARCHAR(100) NOT NULL UNIQUE,
    server_count  INTEGER      NOT NULL DEFAULT 0,
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT ck_clusters_server_count_nonneg CHECK (server_count >= 0)
);
