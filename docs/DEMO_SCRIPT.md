# FleetMind AI — 10-minute demo script

A suggested walkthrough for presenting the project. Start the stack with `docker compose up --build` beforehand and open http://localhost:3000.

## 1. The problem (30 s)
Dispatchers juggle dozens of loads, drivers with legally limited hours, ageing trucks and customer appointments — usually across spreadsheets and phone calls. FleetMind puts all of it in one place and adds an AI copilot that reasons over live data and federal regulations.

## 2. Sign in and role-based access (30 s)
- Show the login page; click **Dispatcher**.
- Mention JWT access/refresh tokens, bcrypt and 5 roles. (Later, show that a dispatcher cannot add a truck — the API returns 403.)

## 3. Dashboard (1 min)
- KPIs: 30-day revenue, rate per mile, on-time %, utilisation (Redis-cached).
- Revenue trend, load pipeline, live map, and **"Needs attention"** alerts generated from data (critical incidents, drivers low on hours, overdue service, expiring CDLs).

## 4. AI dispatch (2 min) ← highlight
- **Dispatch Board** → click a pending load.
- Walk through the ranked drivers: match score, score breakdown bars, reasons (deadhead, HOS, safety, on-time) and warnings.
- Click **Assign** on the best match: the driver, tractor and trailer all change state; the load moves to *Assigned*.
- Open it again → **Start trip** → it moves to *On the road* and shows a **predicted ETA with on-time probability**.

## 5. AI Copilot (2 min) ← highlight
Ask, in order (or use the voice button 🎤):
1. "Give me today's operations briefing"
2. "Which loads are at risk of being late?"
3. "Which trucks are most likely to break down?"
4. "What does the sleeper berth provision allow?" (answer cites the FMCSA document)
5. "Optimize a route from Chicago through Dallas, Memphis and Atlanta"

Point out the tool badges under each answer — the copilot never invents data; every fact comes from a tool call. Mention the LLM mode (Groq/OpenAI/Ollama function calling) and the automatic offline fallback.

## 6. Predictive maintenance and fuel (1.5 min)
- **Maintenance**: trucks ranked by risk score with 30-day failure probability and the factors behind it → **Schedule** service → **Start** (truck goes to the shop) → **Complete** (service interval resets).
- **Fuel Analytics**: MPG by tractor vs fleet average, red outliers, and the AI insight estimating savings.

## 7. Live map and incidents (1 min)
- **Live Map**: trucks moving in real time over WebSockets.
- **Incidents** → **Report incident** (e.g. a high-severity flat tire on an active load) → a toast appears for every connected user, and the incident opens with an AI response playbook referencing the SOP.

## 8. Engineering quality (1 min)
- Layered architecture (routers → services → repositories), domain errors, single Alembic migration, 33 automated tests (SQLite + PostgreSQL), GitHub Actions CI, one-command Docker deployment, production images published to GitHub Container Registry.
- Show `/docs` (Swagger) briefly.

## Likely questions
- **Is the AI a black box?** No — dispatch, ETA and maintenance use explainable weighted models; every recommendation lists its reasons.
- **What if the LLM is down or there is no API key?** The offline engine answers using the same tools; the app never breaks.
- **How would this go to production?** Swap the simulator for an ELD/telematics feed, add a road-network routing engine, and train ETA/maintenance models on historical data.
