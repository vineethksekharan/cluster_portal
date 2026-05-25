"""Application-wide constants."""

# Clusters seeded on first start-up (name -> node/server count).
DEFAULT_CLUSTERS = {
    "Amazon": 850,
    "Michigan": 904,
    "Rhino": 1208,
    "Tahoe": 150,
}

# Upper bound on the node count for any single cluster. Enforced at three
# layers (Pydantic input validation, the CHECK constraint on cluster_node,
# and the UI input) so a bad value is caught wherever it first appears.
MAX_NODE_COUNT = 1_000_000

# Profile names persisted in the `profile` table. These also label the
# entries in settings.users so the seeder knows which profile to assign
# to each configured user.
PROFILE_ADMIN = "Admin"
PROFILE_READONLY = "ReadOnly"
