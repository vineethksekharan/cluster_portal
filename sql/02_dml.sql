-- Reference DML for the Cluster Portal seed data.
-- The application seeds this data programmatically during startup
-- (see app/database.py); this script is included to satisfy the
-- assignment requirement for an explicit DML script.

-- ---------------------------------------------------------------------------
-- Profiles (roles)
-- ---------------------------------------------------------------------------
INSERT INTO profile (profile_name) VALUES
    ('Admin'),
    ('ReadOnly')
ON CONFLICT (profile_name) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Users. password_hash is a bcrypt hash; the hashes below are valid
-- bcrypt('admin') and bcrypt('readonly'). The runtime seeder in
-- app/database.py generates fresh hashes each first-boot rather than
-- relying on these literals.
-- ---------------------------------------------------------------------------
INSERT INTO app_user (username, password_hash) VALUES
    ('admin',    '$2b$12$HoLuTp4pJWVedwU6UQZz5OHQdTWMTuFJuH/xSwHJmd0sbF0PC1lye'),
    ('readonly', '$2b$12$JHsSkVl.QoNxxbLlEAhnxumYLGknLV2BRYfPmyslGXzxCLREB07n6')
ON CONFLICT (username) DO NOTHING;

-- ---------------------------------------------------------------------------
-- User <-> Profile mapping
-- ---------------------------------------------------------------------------
INSERT INTO user_profile (profile_id, user_id)
SELECT p.profile_id, u.user_id
FROM profile p, app_user u
WHERE (p.profile_name, u.username) IN (
    ('Admin',    'admin'),
    ('ReadOnly', 'readonly')
)
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Clusters
-- ---------------------------------------------------------------------------
INSERT INTO cluster (cluster_name) VALUES
    ('Amazon'),
    ('Michigan'),
    ('Rhino'),
    ('Tahoe')
ON CONFLICT (cluster_name) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Cluster node counts (1 row per cluster)
-- ---------------------------------------------------------------------------
INSERT INTO cluster_node (cluster_id, node_count)
SELECT c.cluster_id, v.node_count
FROM cluster c
JOIN (VALUES
    ('Amazon',   850),
    ('Michigan', 904),
    ('Rhino',    1208),
    ('Tahoe',    150)
) AS v(cluster_name, node_count) ON v.cluster_name = c.cluster_name
ON CONFLICT (cluster_id) DO NOTHING;
