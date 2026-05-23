"""Application-wide constants."""

# Clusters seeded on first start-up (name -> node/server count).
DEFAULT_CLUSTERS = {
    "Amazon": 850,
    "Michigan": 904,
    "Rhino": 1208,
    "Tahoe": 150,
}

# User roles.
ROLE_ADMIN = "admin"
ROLE_READONLY = "readonly"
