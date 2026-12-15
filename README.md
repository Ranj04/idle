# idle

Campus-scoped mobile app for discovering casual activities and capturing post-activity
"disposable camera" memories.

Monorepo layout:

```
api/      FastAPI backend (Python 3.12, async, Pydantic v2)
mobile/   Expo + React Native app (TypeScript)
infra/    docker-compose for local dev infra (postgres+postgis, redis, minio)
```

## Prerequisites

- Docker runtime (Colima or Docker Desktop) + `docker compose`
- Node 20+ and `npx`
- Xcode (for the iOS simulator)
- Python 3.12 — only for the optional host-based workflow below

## Quick start

From the repo root:

```bash
make dev
```

This:

1. Builds and starts the backend stack (infra + API) in Docker.
2. Runs database migrations and the dev seed automatically.
3. Launches the Expo iOS simulator for the mobile app.

Then verify the API:

```bash
curl localhost:8000/health   # -> {"status":"ok"}
```

Run `make help` to see all targets. The common ones:

| Target         | What it does                                              |
| -------------- | -------------------------------------------------------- |
| `make dev`     | backend stack + mobile app                                |
| `make backend` | build/start infra + API (detached), run migrations + seed |
| `make mobile`  | `npm install` + `npx expo start --ios`                    |
| `make logs`    | follow the API container logs                             |
| `make test`    | run the API test suite in the container                   |
| `make down`    | stop the backend containers (keeps data)                  |
| `make clean`   | stop containers and wipe volumes                          |

The backend stack runs these services:

| Service  | Port(s)      | Notes                                          |
| -------- | ------------ | ---------------------------------------------- |
| api      | 8000         | FastAPI (hot-reload via bind-mounted source)   |
| postgres | 5432         | PostGIS-enabled (`imresamu/postgis:16-3.4`)    |
| redis    | 6379         | rate-limiting + scheduled jobs                 |
| minio    | 9000 / 9001  | S3-compatible object storage (console on 9001) |

## Pointing the app at the API

The app reads the API base URL from `EXPO_PUBLIC_API_URL` and falls back to
`http://localhost:8000`, which only reaches the host from the iOS simulator. For a
physical device or the Android emulator, set it before starting Expo, e.g. in
`mobile/.env.local` (gitignored):

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000   # your machine's LAN IP
```

## Mobile tests / lint

```bash
cd mobile
npm test            # jest
npm run lint        # expo lint
```

## Optional: run the API on the host

Prefer running the API outside Docker (e.g. for a debugger)? Start just the infra
services in Docker, then run the API locally:

```bash
cd infra && docker compose up -d postgres redis minio

cd ../api
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # defaults already match infra
alembic upgrade head        # apply migrations
python -m app.seed          # load dev seed data
uvicorn app.main:app --reload

pytest          # run tests
ruff check .    # lint
ruff format .   # format
```
