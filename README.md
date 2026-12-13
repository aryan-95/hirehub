# HireHub - job hiring platform (microservices)

Candidates search and apply for jobs. Recruiters post jobs, review applicants and move them through a hiring
pipeline. Candidates get email notifications when they apply and when their status changes.

Built as a realistic workload for a **Cloud / DevOps portfolio**: multiple services, a database, a cache, an
event-driven worker, and production-style operability hooks (probes, metrics, structured logs) already in place.

## Architecture

```
                         ┌────────────┐
 Browser ──► Ingress/ALB │  frontend  │  static SPA (nginx)            GET /
              │          └────────────┘
              ├── /api/auth/*          ──► auth          (JWT, bcrypt, login rate limit)
              ├── /api/jobs/*          ──► jobs          (CRUD, search, Redis list cache)
              └── /api/applications/*  ──► applications  (apply, status pipeline, stats)
                                              │  ▲
                       internal HTTP ─────────┘  └── GET /internal/jobs/{id}  (jobs)
                                              │
                       publishes events ──► Redis Stream  "hirehub:events"
                                              │
                                              ▼
                                       notifications  (consumer group worker → log | AWS SES)

 Data:  PostgreSQL (users, jobs, applications)      Redis (cache, rate limit, event stream)
```

| Service | Port | Owns | Depends on |
|---|---|---|---|
| frontend | 80 | static UI, local reverse proxy | - |
| auth | 8000 | `users` | Postgres, Redis (optional) |
| jobs | 8000 | `jobs` | Postgres, Redis (optional) |
| applications | 8000 | `applications` | Postgres, jobs (HTTP), Redis (events) |
| notifications | 8000 | - | Redis (required) |

Auth is stateless JWT (HS256); every service validates the token with the shared `JWT_SECRET`.
Roles: `candidate`, `recruiter`. Application statuses: applied → reviewing → interview → offered / rejected.

## Run locally

```bash
docker compose up --build -d
python3 scripts/seed.py            # 12 jobs + demo users (or: make seed)
open http://localhost:8080
```

Demo logins (password `Password123!`): `priya@techcorp.dev` (recruiter), `aryan@candidate.dev` (candidate).

Run the tests (no Docker needed - SQLite + fakeredis):
```bash
make venv && make test
```

## Deploy to AWS (CI/CD + EKS)
See **docs/CICD_AND_EKS.md** - GitHub Actions -> ECR (keyless, OIDC) -> EKS behind an ALB, with rollback.
Manifests live in `k8s/` (Kustomize base + `overlays/dev`), AWS setup scripts in `infra/`.

## Operability contract (what your DevOps work plugs into)

| Concern | What the app gives you |
|---|---|
| **Liveness** | `GET /health` on every service |
| **Readiness** | `GET /ready` - checks Postgres (jobs/auth/applications) or Redis + consumer thread (notifications). Redis is *optional* for the API services: they degrade gracefully (no cache / no events) instead of going unready |
| **Metrics** | `GET /metrics` (Prometheus): `http_requests_total`, `http_request_duration_seconds` (labelled by route template), `jobs_created_total`, `jobs_list_cache_total{result}`, `applications_created_total`, `application_status_changes_total`, `logins_total{result}`, `notifications_sent_total`, `notifications_failed_total`, `notifications_stream_pending` |
| **Logs** | JSON to stdout with `service`, `request_id`, `method`, `path`, `status`, `duration_ms` |
| **Tracing hook** | `x-request-id` generated at the edge of each service and propagated on service-to-service calls |
| **Pod identity** | Every response carries `x-served-by: <service>/<pod>` (the UI footer shows it - great for demoing load balancing) |
| **Config** | 12-factor env vars only (table below) |
| **Migrations** | Tables auto-created on startup (`AUTO_MIGRATE=true`). For Kubernetes set it to `false` and run `python -m app.migrate` as an init container / Job |
| **Graceful shutdown** | uvicorn handles SIGTERM; worker stops its consumer thread |
| **Non-root images** | UID 10001, slim base |

### Environment variables

| Var | Used by | Default | Notes |
|---|---|---|---|
| `DATABASE_URL` | auth, jobs, applications | sqlite | `postgresql+psycopg://user:pass@host:5432/db` (RDS) |
| `REDIS_URL` | all | empty (disabled) | `redis://host:6379/0` (ElastiCache) |
| `JWT_SECRET` | all | dev value | **Required when `ENV=production`** (service refuses to start otherwise). Same value in every service. Store in Secrets Manager |
| `ENV` | all | development | set `production` on EKS |
| `AUTO_MIGRATE` | DB services | true | `false` when using a migration Job |
| `JOBS_URL` | applications | `http://jobs:8000` | in-cluster: `http://jobs` (Service DNS) |
| `EMAIL_BACKEND` | notifications | `log` | `ses` sends real email (needs `SES_SENDER`, `AWS_REGION`, IAM via IRSA) |
| `LOG_LEVEL`, `JWT_TTL_MINUTES`, `BCRYPT_ROUNDS` | various | INFO / 120 / 12 | |

### Kubernetes routing (Ingress)

| Path | Service:port |
|---|---|
| `/api/auth` | auth:8000 |
| `/api/jobs` | jobs:8000 |
| `/api/applications` | applications:8000 |
| `/` | frontend:80 |

`/internal/*` routes exist on `jobs` and `notifications` for service-to-service use and **must not** be routed by the Ingress
(add a NetworkPolicy so only `applications` may reach `jobs`).
The frontend's nginx proxy rules are for local Compose only; on EKS the ALB routes straight to the services. Set
`DNS_RESOLVER` to your cluster DNS if you ever use them there.

> **Scaling note:** all services are stateless, so replicas scale freely. The notifications consumer group distributes
> events across pods and re-claims messages from crashed pods after 60 s.

## API summary

| Method & path | Who | Description |
|---|---|---|
| `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` | public / user | Accounts (login limited to 10/min/IP) |
| `GET /api/jobs?q&location&job_type&remote&page&page_size` | public | Search open jobs (cached 30 s; `x-cache: HIT/MISS`) |
| `GET /api/jobs/{id}` | public | Job detail |
| `POST /api/jobs`, `PUT /api/jobs/{id}`, `DELETE /api/jobs/{id}` | recruiter (owner) | Create / edit / close |
| `GET /api/jobs/mine` | recruiter | Own jobs |
| `POST /api/applications` | candidate | Apply `{job_id, cover_letter}` |
| `GET /api/applications/mine` | candidate | Own applications |
| `GET /api/applications/job/{id}`, `GET /api/applications/stats` | recruiter | Applicants and pipeline stats |
| `PATCH /api/applications/{id}/status` | recruiter | Move candidate through the pipeline |

Interactive docs at `/docs` on each service (`kubectl port-forward` or run locally).

## Layout

```
services/shared/hirehub/   config, logging, observability, db, redis, events, security (shared by all services)
services/<svc>/app/        service code            services/<svc>/tests/   tests      services/<svc>/Dockerfile
frontend/                  SPA (no build step) + nginx template
scripts/seed.py            demo data via the public API
docker-compose.yml  Makefile  DEVOPS_ROADMAP.md
.github/workflows/         ci.yml (test, lint, scan, build, push, deploy)  deploy.yml (reusable + manual rollback)
k8s/                       Kustomize base + overlays/dev (in-cluster Postgres/Redis, migration Jobs)
infra/                     eksctl cluster.yaml + numbered bootstrap scripts + teardown.sh
docs/CICD_AND_EKS.md       step-by-step runbook
```
Docker builds use the **repo root as context**: `docker build -f services/jobs/Dockerfile -t hirehub-jobs .`

## Known limitations (intentional - keep the app simple, put effort into the platform)
In-process `create_all` instead of Alembic; no email verification / refresh tokens; no resume file upload;
Redis Stream has no dead-letter queue. These are good extension points (see the roadmap).






candidate 

tripti.aws@gmail.com
Tripti@1234

aryan.95@gmail.com
Aryan@12345
hiring
