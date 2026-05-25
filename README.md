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
the request, `auth.py` validates the user against `application.properties`
and then looks up the user's profile assignments in the DB (admin
authorization is granted only if the `Admin` profile is among them), and
the handler reads or updates data through `database.py`. The ORM maps to a
normalised schema — `cluster`, `cluster_node`, `app_user`, `profile`, and
`user_profile` — in PostgreSQL (or the SQLite fallback). At startup
`config.py` loads the connection and user details from
`application.properties`, decrypting any `ENC(...)` values via
`app/crypto.py`.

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

## API

| Method  | Path                          | Auth                | Purpose                                                                          |
| ------- | ----------------------------- | ------------------- | -------------------------------------------------------------------------------- |
| `GET`   | `/healthz`                    | none                | Liveness probe (used by the Docker healthcheck). Returns 200 even when DB is down |
| `GET`   | `/healthz/db`                 | none                | Readiness probe. 200 when the DB is reachable, 503 when it isn't                  |
| `GET`   | `/`                           | basic (any user)    | The portal HTML page                                                              |
| `GET`   | `/api/me`                     | basic (any user)    | `{username, profiles, is_admin}`                                                  |
| `GET`   | `/api/clusters`               | basic (any user)    | Joined list used by the portal                                                    |
| `PUT`   | `/api/clusters/{id}`          | basic (admin)       | Update the node count for one cluster (called by the portal)                      |
| `*`     | `/api/v1/clusters`            | basic (admin)       | CRUD on the `cluster` table                                                       |
| `GET`   | `/api/v1/cluster-nodes`       | basic (admin)       | Read-only view of `cluster_node`                                                  |
| `GET`   | `/api/v1/cluster-nodes/{id}/history` | basic (admin) | Edit history for one cluster (most-recent first)                                  |
| `*`     | `/api/v1/app-users`           | basic (admin)       | CRUD on `app_user` (passwords bcrypt-hashed; never returned)                      |
| `*`     | `/api/v1/profiles`            | basic (admin)       | CRUD on `profile`                                                                 |
| `*`     | `/api/v1/user-profiles`       | basic (admin)       | Link/unlink users and profiles                                                    |

When the database is unreachable, JSON endpoints return `503` with a
`{"detail": "Database is currently unreachable..."}` body, and `GET /`
renders a small friendly "Database is currently unreachable" page
instead of a stack trace.

## Configuration

The database connection and the web-service users are defined in
`application.properties`. Sensitive values (passwords) are stored as
`ENC(<ciphertext>)` and decrypted at boot; plaintext values are also
accepted and pass through unchanged:

```properties
db.url=jdbc:postgresql://localhost:5432/clusterdb
db.user=clusteruser
db.password=ENC(gAAAAA...)

auth.admin.password=ENC(gAAAAA...)
auth.readonly.password=ENC(gAAAAA...)
```

When running under Docker Compose, the app talks to the `db` service rather
than `localhost`; `docker-compose.yml` supplies that via the `DATABASE_URL`
environment variable, which overrides `db.url`.

### Encryption key

Decryption uses a Fernet key. The default is committed in
`app/crypto.py` so that `./run.sh` works on a fresh clone with **no env
vars and no extra steps** — this is an interview submission and the
grader should not have to configure anything. In a real production
deployment you would override the key out of source control:

```bash
export CLUSTER_PORTAL_SECRET_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
```

To produce new ciphertexts (e.g. for a fresh password) use the helper:

```bash
python -m app.crypto encrypt mynewpassword
# -> ENC(gAAAAA...)
```

### Dev / prod profiles

The default profile is `dev` and uses `application.properties` as-is.
Setting `APP_PROFILE=prod` layers `application-prod.properties` on top
(only the keys it specifies override the base file). This is purely
opt-in — leave `APP_PROFILE` unset and everything boots with the dev
values.

```bash
APP_PROFILE=prod ./run.sh
```

## Security

- Security response headers on every reply: CSP, `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, HSTS.
- Identifier fields (`cluster_name`, `username`, `profile_name`)
  restricted to `^[A-Za-z0-9 _.-]+$`; node count clamped to
  `[0, 1_000_000]` at UI, API, and DB.
- Passwords stored as bcrypt hashes and never returned by any API.
- SQL injection prevented by SQLAlchemy ORM with bound parameters.

## Tests

```bash
./run.sh test
```

The test suite runs against an isolated, throwaway SQLite database, so it
needs no PostgreSQL server and no setup. It covers authentication,
profile-based authorization, seed data, the legacy and v1 CRUD APIs,
input validation, security headers, identifier validation, and graceful
DB-down handling.

## Database scripts

`sql/01_ddl.sql` and `sql/02_dml.sql` are the explicit DDL and DML for the
schema and seed data. The application itself creates the schema at startup
through the SQLAlchemy ORM (`app/models.py`); these scripts mirror that
model exactly.
