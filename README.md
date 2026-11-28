<div align="center">

# 🚛 FleetMind AI

### An AI operations copilot for trucking fleets

*Transportation management system with AI dispatch, ETA prediction, predictive maintenance, route optimisation, live tracking and a conversational copilot grounded in FMCSA regulations.*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=flat-square&logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-3.4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/ScholarTN/fleetmindAI)

<img src="docs/screenshots/dashboard.png" alt="FleetMind dashboard" width="100%" />

</div>

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [Architecture](#architecture)
- [How the AI works](#how-the-ai-works)
- [Roles and permissions](#roles-and-permissions)
- [API](#api)
- [Production deployment](#production-deployment)
- [Local development](#local-development)
- [Testing and CI](#testing-and-ci)
- [Project structure](#project-structure)
- [Limitations and future work](#limitations-and-future-work)

---

## Overview

FleetMind AI helps a carrier's operations team run the day from one screen. It covers:

- **Dispatchers:** choose the right driver for each load.
- **Fleet managers:** catch breakdowns before they happen.
- **Safety managers:** keep every driver within Hours of Service (HOS) limits.

Its core is an **AI copilot** that answers plain-English questions with live company data and cited policy. Examples: *"Recommend a driver for FM-100247"*, *"Which loads are at risk of being late?"*, *"Why can't Cara drive right now?"*.

Every AI feature also works **without an API key**. FleetMind ships transparent decision engines (weighted scoring and operations-research heuristics) and an offline intent engine. Plugging in Groq, OpenAI or a local Ollama model upgrades the copilot to full LLM function calling.

## Features

| Area | What you get |
|---|---|
| **AI Copilot** | Chat in plain English, by text or **voice** (Web Speech API, with optional read-aloud). Uses 15 tools over live data plus a policy knowledge base, and shows which tools and sources it used. |
| **AI dispatch recommendations** | Ranks every free driver for a load by deadhead distance, HOS sufficiency, safety, on-time history and cycle time, with reasons and warnings. Suggests the best tractor and a matching trailer, then assigns in one click. |
| **ETA prediction** | Simulates the remaining trip using FMCSA rules (11-h driving limit, 14-h window, 30-min break, 10-h rest) and adds delay from open incidents. Gives an on-time probability and a list of at-risk loads. |
| **Predictive maintenance** | A 0–100 risk score from miles and days since service, age, lifetime mileage and recent breakdowns. Gives a 30-day failure probability and a recommended action. |
| **Route optimisation** | Multi-stop routing with nearest-neighbour + 2-opt. Reports HOS-aware trip time, fuel cost, CO₂ and the miles saved versus the original order. |
| **Fuel analytics** | MPG per tractor measured between fill-ups, comparison with the fleet average, weekly spend, CO₂, and estimated savings. |
| **Driver performance** | Composite score and tier (Elite / Strong / Developing / At risk), with strengths and coaching suggestions. |
| **Live fleet map** | Truck positions streamed over **WebSockets**. A telematics simulator moves in-transit loads, burns fuel and HOS, refuels and auto-delivers. |
| **Dispatch board** | Kanban view of pending, assigned, on-the-road and delivered loads, with a full load lifecycle (pickup → loaded → in transit → delivered). |
| **Incident management** | Incidents get an AI response playbook from company SOPs on creation. Driver illness and serious breakdowns automatically update driver and truck state. |
| **Fleet management** | Drivers (HOS logging, 10-h reset, 34-h restart), trucks (driver assignment, service tracking), trailers, maintenance scheduling and fuel logging. |
| **Analytics dashboard** | Revenue, rate per mile, on-time %, utilisation, operating cost ratio, top lanes and auto-generated alerts. Cached in Redis. |
| **Reports** | CSV export for loads, drivers, trucks, trailers, incidents, maintenance, fuel, driver performance and maintenance forecast. |
| **Security** | JWT access and refresh tokens, bcrypt password hashing, role-based access control on every write, and no self-service admin sign-up. |

## Screenshots

| AI dispatch recommendations | AI Copilot |
|---|---|
| ![AI dispatch](docs/screenshots/ai-dispatch.png) | ![Copilot](docs/screenshots/copilot.png) |
| **Predictive maintenance** | **Fuel analytics** |
| ![Maintenance](docs/screenshots/predictive-maintenance.png) | ![Fuel](docs/screenshots/fuel-analytics.png) |
| **Drivers and Hours of Service** | **Sign in** |
| ![Drivers](docs/screenshots/drivers.png) | ![Login](docs/screenshots/login.png) |

The UI also has a light theme and a mobile layout.

## Quick start

Requirements: **Docker** with Docker Compose.

```bash
git clone https://github.com/ScholarTN/fleetmindAI.git
```

```bash
cd fleetmindAI
```

```bash
docker compose up --build
```

| URL | What |
|---|---|
| http://localhost:3000 | The web app |
| http://localhost:8000/docs | Interactive API docs (Swagger) |

On first start the backend runs its migrations and loads a realistic demo fleet:

- 32 drivers, 30 tractors and 34 trailers
- 262 loads, including 30 days of history and loads moving right now
- 90 days of fuel data
- maintenance records and incidents

**Demo accounts** (password `password123`). The login page has one-click buttons for these.

| Email | Role |
|---|---|
| admin@fleetmind.ai | Administrator |
| dispatcher@fleetmind.ai | Dispatcher |
| fleet@fleetmind.ai | Fleet Manager |
| safety@fleetmind.ai | Safety Manager |
| drivers@fleetmind.ai | Driver Manager |

### Turning on an LLM (optional)

Copy `env.example` to `.env` and set one of the following, then run `docker compose up -d` again:

```bash
GROQ_API_KEY=gsk_...          # free tier, llama-3.3-70b-versatile
# or
OPENAI_API_KEY=sk-...         # gpt-4o-mini
# or run a local model
LLM_PROVIDER=ollama
OLLAMA_MODEL=llama3.2
```

With no key, the copilot uses the built-in offline engine, which calls the same tools.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React + TypeScript SPA<br/>Tailwind · Recharts · Leaflet]
    end
    subgraph Frontend container
        NGINX[nginx<br/>static files + reverse proxy]
    end
    subgraph Backend container
        API[FastAPI routers<br/>JWT + RBAC]
        SVC[Service layer<br/>business rules]
        INTEL[Decision engines<br/>dispatch · ETA · maintenance · routing]
        COP[AI Copilot<br/>tool calling + offline engine]
        KB[(Knowledge base<br/>BM25 over SOPs & FMCSA rules)]
        SIM[Telematics simulator]
        REPO[Repository layer<br/>SQLAlchemy 2.0 async]
    end
    DB[(PostgreSQL 16)]
    REDIS[(Redis cache)]
    LLM[[Groq / OpenAI / Ollama]]

    UI -- HTTPS /api --> NGINX --> API
    UI -- WebSocket /ws/live --> NGINX
    API --> SVC --> REPO --> DB
    SVC --> INTEL
    API --> COP --> INTEL
    COP --> KB
    COP -. optional .-> LLM
    SVC <--> REDIS
    SIM --> REPO
    SIM -- positions & events --> API
```

The backend uses a layered design:

- **Routers** do HTTP work only.
- **Services** hold the business rules and raise domain errors.
- **Repositories** handle data access and never commit.
- The **request-scoped session** in `get_db` owns the transaction.

## How the AI works

**The copilot loop.** With an LLM configured, the model receives the user's question, the conversation history and 15 tool schemas. It decides which tools to call, FleetMind runs them against live data, and the model writes an answer from the results (up to 5 rounds). The system prompt forbids inventing drivers, loads or policies. If the provider fails, FleetMind falls back to the offline engine automatically.

**The offline engine.** An intent router maps the question (load numbers, city names, driver names, keywords) to the same tools and renders structured markdown answers. Demos and CI never depend on a network call.

**The knowledge base.** Six company documents live in `backend/data/knowledge`: FMCSA Hours of Service, the driver handbook, the incident SOP, the dispatch guide, the maintenance policy and the safety manual. They are split into heading-aware sections and searched with **BM25**. Admins can upload more `.md`, `.txt` or `.pdf` files from the Admin page.

**The decision engines** (`backend/app/services/intelligence.py`) are deliberately explainable:

- **Dispatch score** = proximity 35% + HOS 25% + safety 20% + on-time 15% + cycle 5%.
- **ETA** = HOS-aware trip simulation + incident delays + traffic buffer. On-time probability comes from a logistic curve on the slack hours.
- **Maintenance risk** = weighted mileage, time, age, wear and breakdown factors.
- **Routing** = nearest-neighbour construction improved by 2-opt local search, using great-circle miles × a 1.18 road circuity factor.

## Roles and permissions

| Action | Admin | Dispatcher | Fleet Mgr | Safety Mgr | Driver Mgr |
|---|:-:|:-:|:-:|:-:|:-:|
| View everything, use the copilot, export reports | ✅ | ✅ | ✅ | ✅ | ✅ |
| Book, dispatch and update loads | ✅ | ✅ | ✅ | | |
| Create and edit trucks, trailers and maintenance | ✅ | | ✅ | | |
| Create and edit drivers | ✅ | | ✅ | | ✅ |
| Resolve incidents | ✅ | ✅ | ✅ | ✅ | |
| Manage users, upload knowledge documents | ✅ | | | | |

## API

There are 73 endpoints under `/api/v1`, all documented at `/docs`. Highlights:

| Endpoint | Purpose |
|---|---|
| `POST /auth/login` · `POST /auth/refresh` | JWT access and refresh tokens |
| `GET /analytics/dashboard` | KPIs, trends, alerts (Redis-cached) |
| `GET /dispatch/recommendations/{load_id}` | AI driver ranking for a load |
| `POST /dispatch/assign` | Assign with HOS, equipment and capacity validation |
| `POST /loads/{id}/status` | Lifecycle transitions that release resources on delivery |
| `GET /loads/{id}/eta` · `GET /loads/at-risk` | ETA prediction |
| `GET /trucks/maintenance-forecast` | Predictive maintenance for the whole fleet |
| `POST /routes/optimize` | Multi-stop route optimisation |
| `GET /fuel/analytics` | MPG, spend, CO₂ and savings insights |
| `POST /ai/chat` | Copilot |
| `GET /reports/{name}.csv` | CSV exports |
| `WS /ws/live?token=…` | Real-time positions and events |

## Production deployment

### One-click on Render (free)

1. Click **Deploy to Render** above and sign in with GitHub.
2. Render reads `render.yaml` and creates a free PostgreSQL database plus one web service. That service is built from the root `Dockerfile` and serves both the API and the React app.
3. Optionally paste a `GROQ_API_KEY` when prompted (leave it blank to use the offline AI engine), then click **Apply**.

The first build takes about 5–10 minutes. On start-up the service runs its migrations and loads the demo fleet. Your live link is the service URL Render shows, e.g. `https://fleetmind-ai.onrender.com`. Sign in with `admin@fleetmind.ai` / `password123`.

Free-plan notes:

- The service sleeps after about 15 minutes without traffic, so the first visit after that takes about a minute to wake it.
- Render's free databases are time-limited; see Render's pricing page for the current terms.
- Every push to `master` redeploys automatically.

### Self-hosted with Docker

Every push to `master` runs `.github/workflows/release.yml`, which publishes production images to GitHub Container Registry:

- `ghcr.io/scholartn/fleetmind-backend`
- `ghcr.io/scholartn/fleetmind-frontend`

Each is tagged `latest`, with the short commit SHA, and with the version when you push a tag such as `v1.0.0`. To run them on any server with Docker:

```bash
curl -O https://raw.githubusercontent.com/ScholarTN/fleetmindAI/master/docker-compose.prod.yml
```

```bash
curl -o .env https://raw.githubusercontent.com/ScholarTN/fleetmindAI/master/env.production.example
```

Edit `.env`: set `PUBLIC_URL`, plus `SECRET_KEY` and `POSTGRES_PASSWORD` (generate each with `openssl rand -hex 32`). Set `SEED_DEMO_DATA=true` for a showcase instance. Then start it:

```bash
docker compose -f docker-compose.prod.yml up -d
```

Production hardening built in:

- **Safe-config check.** The backend refuses to start with the default secret key, `DEBUG` on, or the default database password.
- **Login protection.** An email is locked out for 5 minutes after 10 failed sign-ins.
- **Security headers.** Both nginx and the API send `nosniff`, frame denial and a referrer policy; HSTS is added in production.
- **Minimal exposure.** Containers run as non-root. The database and Redis are not exposed; only the web container publishes a port.
- **Resilience.** Every service has a health check and restarts automatically. Redis is capped at 128 MB.
- **Startup tasks.** Migrations run automatically on start.

Put the web container behind a TLS-terminating proxy (Caddy, Traefik, Cloudflare or a cloud load balancer) for HTTPS. If a registry package is private, run `docker login ghcr.io` first, or make it public under the repository's **Packages** settings.

## Local development

**Backend** (Python 3.12+, PostgreSQL 16; Redis is optional):

```bash
cd backend
```

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -r requirements/dev.txt
```

```bash
alembic upgrade head && python -m scripts.seed
```

```bash
uvicorn app.main:app --reload
```

By default the backend expects PostgreSQL on `localhost:5433`, which matches the Compose port mapping. Override this with `DATABASE_URL`. To reset the demo data, run `python -m scripts.seed --reset`.

**Frontend** (Node 20+). Vite proxies `/api` and `/ws` to `localhost:8000`:

```bash
cd frontend
```

```bash
npm install
```

```bash
npm run dev
```

## Testing and CI

```bash
cd backend && pytest -q
```

The 33 tests cover:

- authentication, RBAC, login rate limiting and the production config checks
- CRUD and validation
- the full dispatch lifecycle and its business rules
- the decision engines (FMCSA drive-plan maths, route optimisation, maintenance risk)
- copilot intents, the knowledge base, and the LLM function-calling loop (using a fake provider), including fallback when the provider fails

Tests run on SQLite by default. Set `TEST_DATABASE_URL` to run them on PostgreSQL.

GitHub Actions (`.github/workflows/ci.yml`) runs:

- ruff
- the tests on SQLite **and** PostgreSQL
- a migration up/seed/down round trip
- the frontend type-check and build
- the Docker image builds

Pushes to `master` also publish the images to GitHub Container Registry (see [Production deployment](#production-deployment)).

## Project structure

```
fleetmindAI/
├── backend/
│   ├── app/
│   │   ├── ai/              # copilot, tools, knowledge base (BM25), LLM client
│   │   ├── api/routes/      # FastAPI routers (auth, drivers, trucks, loads, dispatch, ai, …)
│   │   ├── core/            # config, security, database, cache, geo, websocket events
│   │   ├── models/          # SQLAlchemy models
│   │   ├── repositories/    # generic async repository + per-model repositories
│   │   ├── schemas/         # Pydantic request/response models
│   │   └── services/        # business logic, decision engines, analytics, simulator
│   ├── alembic/             # migrations
│   ├── data/knowledge/      # policy documents for the copilot
│   ├── scripts/             # seed + container entrypoint
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/             # typed API client, React Query hooks
│       ├── components/      # design system, layout, map, load drawer
│       ├── hooks/           # auth + live WebSocket feed
│       └── pages/           # 14 screens
├── docs/                    # screenshots, demo script
└── docker-compose.yml
```

## Limitations and future work

- **Positions are simulated.** Positions come from a built-in simulator rather than real ELD or telematics hardware. Integrating a provider such as Samsara or Motive would replace `services/simulator.py`.
- **Routing uses straight-line distances.** It works from great-circle distances over a 50-city freight-hub gazetteer, not a road network. A routing engine (OSRM, Google Routes) would give turn-by-turn miles.
- **The models are rule-based.** The prediction models are transparent and rule-based. With enough historical data, they could be replaced or calibrated with trained models (e.g. gradient boosting for ETA).
- **Map tiles need internet access.** The map uses CARTO / OpenStreetMap tiles.

## License

MIT — see [LICENSE](LICENSE).
