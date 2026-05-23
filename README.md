# Cluster Portal

A FastAPI portal that tracks the number of node servers in four clusters
(Amazon, Michigan, Rhino, Tahoe). Admin users can edit the counts inline;
read-only users can only view them. Data is persisted in PostgreSQL through
the SQLAlchemy ORM.

## Requirements

There are two ways to run the project, with different requirements:

- **With Docker (recommended).** Only Docker is needed. The app runs in a
  container with its own bundled Python 3.12.
- **Without Docker.** The no-Docker fallback and `./run.sh test` run on the
  host's Python directly, and require **Python 3.11, 3.12, or 3.13**.

## Architecture

```text
+---------------------------------+
|    Browser (admin / readonly)   |
+---------------------------------+
                 |
                 |  HTTP Basic Auth
                 v
+---------------------------------+
|      FastAPI app (Uvicorn)      |
|   main.py  auth.py  index.html  |
+---------------------------------+
                 |
                 |  data-access calls
                 v
+---------------------------------+
|     database.py + models.py     |
|          SQLAlchemy ORM         |
+---------------------------------+
                 |
                 v
+---------------------------------+
|      PostgreSQL  or  SQLite     |
+---------------------------------+
```

**Request flow:** the browser sends HTTP Basic credentials, `main.py` routes
the request, `auth.py` validates the user and enforces the role, and the
handler reads or updates data through `database.py`. The `Cluster` ORM model
maps that to the `clusters` table in PostgreSQL (or the SQLite fallback). At
startup `config.py` loads the connection and user details from
`application.properties`.

`run.sh` chooses the backend at startup: PostgreSQL via Docker Compose when
Docker is running, or a local SQLite database otherwise.

## Run

```bash
./run.sh
```

`run.sh` adapts to the machine so it never fails to start:

- **If Docker is running** it brings up PostgreSQL and the web service
  together (via `docker-compose.yml`), creates the schema, and seeds the
  four clusters. PostgreSQL is the intended database.
- **If Docker is not available** it falls back to running the app on a
  local SQLite database, so it still works on any laptop with just Python.

It prints which mode it chose, then serves on http://localhost:8000.
Sign in:

| Username   | Password   | Access        |
| ---------- | ---------- | ------------- |
| `admin`    | `admin`    | view and edit |
| `readonly` | `readonly` | view only     |

Stop it with `Ctrl+C`.

Data persists across restarts — the PostgreSQL volume is kept, so admin
edits survive a restart. To deliberately wipe the database back to the
seed defaults, run `./run.sh reset`.

## Configuration

The database connection and the web-service users are defined in
`application.properties`:

```properties
db.url=jdbc:postgresql://localhost:5432/clusterdb
db.user=clusteruser
db.password=clusterpass
```

When running under Docker Compose, the app talks to the `db` service rather
than `localhost`; `docker-compose.yml` supplies that via the `DATABASE_URL`
environment variable, which overrides `db.url`. 

## Tests

```bash
./run.sh test
```

The test suite runs against an isolated, throwaway SQLite database, so it
needs no PostgreSQL server and no setup. It covers authentication, role
permissions, seed data, the update API, and input validation.

## Database scripts

`sql/01_ddl.sql` and `sql/02_dml.sql` are the explicit DDL and DML for the
schema and seed data. The application itself creates the schema at startup
through the SQLAlchemy ORM (`app/models.py`); these scripts mirror that
model exactly.
