#!/usr/bin/env bash
#
# ./run.sh         Start the Cluster Portal.
#                    - Inside a Docker container -> launch uvicorn directly
#                      (this is the path the container CMD takes)
#                    - On the host with Docker   -> PostgreSQL + the app
#                      (docker compose up)
#                    - On the host without Docker -> the app on SQLite
#                      (local Python, no database server needed)
# ./run.sh test    Run the test suite (SQLite - no database server needed).
# ./run.sh reset   Wipe the database (PostgreSQL volume or SQLite file).
#
set -e
cd "$(dirname "$0")"

if [ -f /.dockerenv ] && [ -z "$1" ]; then
    exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
fi

setup_venv() {
    if [ ! -d ".venv" ]; then
        python3 -m venv .venv
    fi
    source .venv/bin/activate
    pip install -q -r "$1"
}

# --- locate a Docker Compose command (v2 plugin or v1 binary) ------------
DC=""
if docker compose version >/dev/null 2>&1; then
    DC="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
    DC="docker-compose"
fi

# --- test mode -----------------------------------------------------------
if [ "${1:-start}" = "test" ]; then
    setup_venv requirements-dev.txt
    pytest
    exit 0
fi

# --- reset mode: deliberately wipe the database --------------------------
# Wipes both backends: the SQLite file always, and the PostgreSQL volume
# too when the Docker daemon is actually running.
if [ "$1" = "reset" ]; then
    if [ -n "$DC" ] && docker info >/dev/null 2>&1; then
        echo "Wiping the PostgreSQL data volume and the local SQLite database..."
        $DC down -v
    else
        echo "Removing the local SQLite database..."
    fi
    rm -f clusters.db
    exit 0
fi

# --- choose the backend --------------------------------------------------
# Use PostgreSQL via Docker only if Compose exists AND the daemon is up.
# Data persists across restarts; use "./run.sh reset" to wipe it.
if [ -n "$DC" ] && docker info >/dev/null 2>&1; then
    echo "Docker detected -> starting PostgreSQL + the web service."
    $DC up --build
else
    echo "Docker not available -> starting on SQLite (no database server needed)."
    setup_venv requirements.txt
    export DATABASE_URL="sqlite:///clusters.db"
    python -m uvicorn app.main:app --port 8000
fi
