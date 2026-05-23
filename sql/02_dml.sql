-- Reference DML for the Cluster Portal seed data.
-- The application seeds this data programmatically during startup,
-- but this file is included to satisfy the assignment requirement
-- for explicit database DML scripts.

INSERT INTO clusters (name, server_count) VALUES
    ('Amazon',   850),
    ('Michigan', 904),
    ('Rhino',    1208),
    ('Tahoe',    150)
ON CONFLICT (name) DO NOTHING;
