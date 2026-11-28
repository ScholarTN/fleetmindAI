"""
FleetMind Copilot.

* With an LLM provider configured (Groq / OpenAI / Ollama) the model plans and
  calls FleetMind tools in a loop (function calling), then writes the answer.
* Without one, a deterministic intent engine runs the same tools and renders a
  structured answer — so the copilot always works in demos and CI.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import Provider, get_client, resolve_provider
from app.ai.prompts import SYSTEM_PROMPT
from app.ai.tools import FleetTools, openai_tools, run_tool
from app.core import geo
from app.core.logging import logger

LOAD_RE = re.compile(r"\bFM-?\d{4,}\b", re.I)
MAX_TOOL_ROUNDS = 5


@dataclass
class CopilotReply:
    answer: str
    provider: str
    model: str | None = None
    tools_used: list[str] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    data: dict | None = None


def _fmt_dt(value: str | datetime | None) -> str:
    if not value:
        return "—"
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    return dt.strftime("%a %b %d, %H:%M UTC")


class FleetCopilot:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.tools = FleetTools(db)
        self.provider: Provider | None = resolve_provider()

    async def chat(self, message: str, history: list[dict] | None = None) -> CopilotReply:
        if self.provider:
            try:
                return await self._llm_chat(message, history or [])
            except Exception as exc:
                logger.warning("LLM provider %s failed (%s) — falling back to offline engine",
                               self.provider.name, exc)
                reply = await self._offline_chat(message)
                reply.answer += f"\n\n_⚠️ {self.provider.name} was unreachable, so this answer came from the offline engine._"
                return reply
        return await self._offline_chat(message)

    # ── LLM with function calling ───────────────────────────────────────────
    async def _llm_chat(self, message: str, history: list[dict]) -> CopilotReply:
        client = get_client(self.provider)
        messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT.format(today=date.today().isoformat())}]
        for h in history[-10:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": str(h["content"])[:4000]})
        messages.append({"role": "user", "content": message})
        used, sources = [], []
        for _ in range(MAX_TOOL_ROUNDS):
            resp = await client.chat.completions.create(
                model=self.provider.model, messages=messages, tools=openai_tools(),
                tool_choice="auto", temperature=0.1,
            )
            msg = resp.choices[0].message
            if not msg.tool_calls:
                return CopilotReply(msg.content or "", self.provider.name, self.provider.model, used, sources)
            messages.append({"role": "assistant", "content": msg.content or "",
                             "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
            for tc in msg.tool_calls:
                result = await run_tool(self.tools, tc.function.name, tc.function.arguments)
                used.append(tc.function.name)
                if tc.function.name == "search_knowledge_base":
                    sources += [{"title": r["title"], "source": r["source"]} for r in result.get("results", [])]
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": json.dumps(result, default=str)[:12000]})
        resp = await client.chat.completions.create(model=self.provider.model, messages=messages, temperature=0.1)
        return CopilotReply(resp.choices[0].message.content or "", self.provider.name, self.provider.model, used, sources)

    # ── Offline intent engine ───────────────────────────────────────────────
    async def _offline_chat(self, message: str) -> CopilotReply:
        text = message.lower()
        load_ref = LOAD_RE.search(message)
        load_number = load_ref.group(0).upper().replace("FM", "FM-").replace("FM--", "FM-") if load_ref else None
        cities = sorted((c for c in geo.CITY_COORDS if c.split(",")[0].lower() in text),
                        key=lambda c: text.find(c.split(",")[0].lower()))

        def has(*words: str) -> bool:
            return any(w in text for w in words)

        if load_number and has("recommend", "assign", "best driver", "who should", "suggest", "dispatch"):
            return await self._answer_recommend(load_number)
        if load_number and has("eta", "arrive", "late", "when", "on time", "on-time", "deliver"):
            return await self._answer_eta(load_number)
        if load_number:
            return await self._answer_load(load_number)
        if has("route", "optimi", "stops", "multi-stop") and len(cities) >= 2:
            return await self._answer_route(cities)
        if has("maintenance", "service", "break down", "breakdown", "predictive", "repair", "failure", "fail ",
               "truck health", "risky truck", "most at risk"):
            return await self._answer_maintenance()
        if has("at risk", "at-risk", "late", "delay", "behind schedule"):
            return await self._answer_at_risk()
        if has("fuel", "mpg", "diesel", "gallon"):
            return await self._answer_fuel()
        if has("performance", "leaderboard", "top driver", "best drivers", "coaching", "ranking"):
            return await self._answer_leaderboard()
        if has("incident", "accident", "breakdowns", "issues", "problems"):
            return await self._answer_incidents()
        if has("available driver", "free driver", "who is available", "drivers available", "available drivers"):
            return await self._answer_available()
        if has("pending", "unassigned", "open loads", "need a driver", "need drivers"):
            return await self._answer_loads("pending")
        if has("in transit", "on the road", "active loads", "moving"):
            return await self._answer_loads("active")
        driver_name = await self._mentioned_driver(message)
        if driver_name:
            return await self._answer_driver(driver_name)
        if has("summary", "overview", "status", "how is", "how are", "dashboard", "today", "kpi", "brief"):
            return await self._answer_summary()
        return await self._answer_knowledge(message)

    async def _mentioned_driver(self, message: str) -> str | None:
        words = re.findall(r"\b[A-Z][a-z]+\b", message)
        for i in range(len(words) - 1):
            if await self.tools.find_driver(f"{words[i]} {words[i + 1]}"):
                return f"{words[i]} {words[i + 1]}"
        for w in words:
            if w.lower() in {"fleetmind", "what", "why", "how", "who", "when", "can", "the", "is", "show", "give"}:
                continue
            if await self.tools.find_driver(w):
                return w
        return None

    async def _answer_recommend(self, load_number: str) -> CopilotReply:
        data = await self.tools.recommend_drivers_for_load(load_number)
        if "error" in data:
            return CopilotReply(f"I couldn't build a recommendation: {data['error']}", "offline", tools_used=["recommend_drivers_for_load"])
        recs = data["recommendations"]
        if not recs:
            return CopilotReply(f"No drivers are currently available for **{data['load_number']}**.", "offline",
                                tools_used=["recommend_drivers_for_load"])
        best = recs[0]
        lines = [f"### Dispatch recommendation for {data['load_number']}",
                 f"**Lane:** {data['lane']} · {data['miles']:,} mi · ~{data['trip_plan']['elapsed_hours']} h door-to-door\n",
                 f"**Best match: {best['driver_name']}** (score **{best['score']}**/100)"]
        lines += [f"- {r}" for r in best["reasons"]]
        if best["suggested_truck_number"]:
            lines.append(f"- Equipment: tractor **{best['suggested_truck_number']}**"
                         + (f" + trailer **{best['suggested_trailer_number']}**" if best["suggested_trailer_number"] else ""))
        lines += [f"- ⚠️ {w}" for w in best["warnings"]]
        if len(recs) > 1:
            lines += ["", "| Rank | Driver | Score | Deadhead | HOS left | Safety |", "|---|---|---|---|---|---|"]
            for i, r in enumerate(recs, 1):
                lines.append(f"| {i} | {r['driver_name']} | {r['score']} | {r['deadhead_miles']} mi | "
                             f"{r['hos_drive_remaining']:.1f} h | {r['safety_score']:.0f} |")
        lines.append(f"\n_Evaluated {data['candidates_evaluated']} drivers on proximity, HOS, safety, on-time history and cycle time._")
        return CopilotReply("\n".join(lines), "offline", tools_used=["recommend_drivers_for_load"], data=data)

    async def _answer_eta(self, load_number: str) -> CopilotReply:
        eta = await self.tools.predict_eta(load_number)
        if "error" in eta:
            return CopilotReply(eta["error"], "offline", tools_used=["predict_eta"])
        if eta["status"] == "delivered":
            return CopilotReply(f"**{eta['load_number']}** was delivered at {_fmt_dt(eta['eta'])}.", "offline",
                                tools_used=["predict_eta"])
        icon = {"low": "🟢", "medium": "🟡", "high": "🔴"}[eta["risk"]]
        lines = [f"### ETA for {eta['load_number']}",
                 f"- **Predicted arrival:** {_fmt_dt(eta['eta'])}",
                 f"- **Appointment:** {_fmt_dt(eta['delivery_appointment'])}",
                 f"- **On-time probability:** {icon} **{eta['on_time_probability']:.0%}** ({eta['slack_hours']:+.1f} h slack)",
                 "", "**How this was calculated:**"] + [f"- {f}" for f in eta["factors"]]
        if eta["risk"] != "low":
            lines.append("\n**Suggested action:** notify the receiver now and request a later appointment, "
                         "or evaluate a relay driver to avoid the HOS rest.")
        return CopilotReply("\n".join(lines), "offline", tools_used=["predict_eta"], data=eta)

    async def _answer_load(self, load_number: str) -> CopilotReply:
        l = await self.tools.get_load(load_number)
        if "error" in l:
            return CopilotReply(l["error"], "offline", tools_used=["get_load"])
        lines = [f"### Load {l['load_number']} — {l['status'].replace('_', ' ').title()}",
                 f"- **Lane:** {l['lane']} ({l['miles']:,} mi)",
                 f"- **Customer:** {l['customer']} · {l['commodity']} · {l['weight_lbs']:,} lbs ({l['trailer'].replace('_', ' ')})",
                 f"- **Pickup:** {_fmt_dt(l['pickup'])} · **Delivery:** {_fmt_dt(l['delivery'])}",
                 f"- **Rate:** ${l['rate_usd']:,.0f} · **Priority:** {l['priority']}",
                 f"- **Driver:** {l['driver'] or 'unassigned'} · **Truck:** {l['truck'] or '—'}"]
        if l["status"] == "pending":
            lines.append(f"\nAsk me _“recommend a driver for {l['load_number']}”_ to dispatch it.")
        elif l["status"] != "delivered":
            lines.append(f"\nProgress: **{l['progress_pct']}%** — ask _“ETA for {l['load_number']}”_ for a prediction.")
        return CopilotReply("\n".join(lines), "offline", tools_used=["get_load"], data=l)

    async def _answer_route(self, cities: list[str]) -> CopilotReply:
        start, stops = cities[0], cities[1:]
        r = await self.tools.optimize_route(start, stops)
        if "error" in r:
            return CopilotReply(r["error"], "offline", tools_used=["optimize_route"])
        lines = [f"### Optimised route from {start}",
                 " → ".join([start] + r["optimized_stops"]), "",
                 f"- **Total:** {r['total_miles']:,} mi (saved **{r['miles_saved']:,} mi / {r['savings_pct']}%** vs. the order given)",
                 f"- **Drive time:** {r['drive_hours']} h · **Elapsed incl. HOS:** {r['elapsed_hours']} h "
                 f"({r['rest_periods']} rest, {r['breaks']} breaks)",
                 f"- **Fuel:** {r['fuel_gallons']} gal ≈ ${r['fuel_cost']:,.0f} · **CO₂:** {r['co2_kg']:,} kg",
                 "", "| Leg | Miles | Drive h |", "|---|---|---|"]
        lines += [f"| {l['from']} → {l['to']} | {l['miles']} | {l['drive_hours']} |" for l in r["legs"]]
        return CopilotReply("\n".join(lines), "offline", tools_used=["optimize_route"], data=r)

    async def _answer_at_risk(self) -> CopilotReply:
        data = await self.tools.at_risk_loads()
        if not data["count"]:
            return CopilotReply("✅ All active loads are tracking on time.", "offline", tools_used=["at_risk_loads"])
        lines = [f"### {data['count']} load(s) at risk of late delivery", "",
                 "| Load | Risk | On-time | Slack | ETA |", "|---|---|---|---|---|"]
        for e in data["loads"]:
            lines.append(f"| {e['load_number']} | {e['risk']} | {e['on_time_probability']:.0%} | "
                         f"{e['slack_hours']:+.1f} h | {_fmt_dt(e['eta'])} |")
        lines.append("\nPrioritise customer notifications for high-risk loads and check whether a relay can avoid a 10-hour rest.")
        return CopilotReply("\n".join(lines), "offline", tools_used=["at_risk_loads"], data=data)

    async def _answer_maintenance(self) -> CopilotReply:
        data = await self.tools.maintenance_forecast()
        lines = ["### Predictive maintenance — highest-risk tractors", "",
                 "| Truck | Risk | 30-day failure prob. | Service in | Key factor |", "|---|---|---|---|---|"]
        for t in data["trucks"]:
            lines.append(f"| {t['truck_number']} | **{t['risk_level']}** ({t['risk_score']}) | "
                         f"{t['failure_probability_30d']:.0%} | {t['days_to_service']} d | {t['factors'][0]} |")
        top = data["trucks"][0] if data["trucks"] else None
        if top:
            lines.append(f"\n**Recommended:** {top['truck_number']} — {top['recommended_action']}")
        return CopilotReply("\n".join(lines), "offline", tools_used=["maintenance_forecast"], data=data)

    async def _answer_fuel(self) -> CopilotReply:
        f = await self.tools.fuel_analytics()
        lines = [f"### Fuel analytics — last {f['period_days']} days",
                 f"- **Spend:** ${f['total_cost']:,.0f} on {f['total_gallons']:,.0f} gal (avg ${f['avg_price_per_gallon']:.2f}/gal)",
                 f"- **Fleet MPG:** {f['fleet_avg_mpg'] or '—'} · **CO₂:** {f['co2_tonnes']} t"]
        if f["per_truck"]:
            lines += ["", "**Least efficient tractors:**"]
            lines += [f"- {r['truck_number']}: {r['mpg']} mpg ({r['vs_fleet_pct']:+}% vs fleet)"
                      for r in f["per_truck"] if r["mpg"]][:4]
        if f["insights"]:
            lines += ["", "**Insights:**"] + [f"- {i}" for i in f["insights"]]
        return CopilotReply("\n".join(lines), "offline", tools_used=["fuel_analytics"], data=f)

    async def _answer_leaderboard(self) -> CopilotReply:
        d = await self.tools.driver_leaderboard()
        lines = ["### Driver performance", "", "| Driver | Score | Tier | Highlights |", "|---|---|---|---|"]
        for r in d["top"]:
            lines.append(f"| {r['driver_name']} | {r['score']} | {r['tier']} | {', '.join(r['strengths'][:2])} |")
        lines += ["", "**Coaching opportunities:**"]
        for r in d["bottom"]:
            lines.append(f"- **{r['driver_name']}** ({r['score']}): {'; '.join(r['improvements'][:2]) or 'review recent loads'}")
        return CopilotReply("\n".join(lines), "offline", tools_used=["driver_leaderboard"], data=d)

    async def _answer_incidents(self) -> CopilotReply:
        d = await self.tools.recent_incidents()
        if not d["count"]:
            return CopilotReply("✅ There are no open incidents.", "offline", tools_used=["recent_incidents"])
        icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
        lines = [f"### {d['count']} open incident(s)"]
        lines += [f"- {icon[i['severity']]} **{i['title']}** — {i['type'].replace('_', ' ')}, {i['location'] or 'unknown'} "
                  f"({i['number']})" for i in d["incidents"]]
        lines.append("\nOpen an incident in the Incidents page to see FleetMind's step-by-step response playbook.")
        return CopilotReply("\n".join(lines), "offline", tools_used=["recent_incidents"], data=d)

    async def _answer_available(self) -> CopilotReply:
        d = await self.tools.list_available_drivers()
        lines = [f"### {d['count']} drivers available for dispatch", "",
                 "| Driver | Location | Drive h | Duty h | Safety | On-time |", "|---|---|---|---|---|---|"]
        lines += [f"| {x['name']} | {x['location']} | {x['hos_drive_h']:.1f} | {x['hos_duty_h']:.1f} | "
                  f"{x['safety_score']:.0f} | {x['on_time_rate']:.0%} |" for x in d["drivers"]]
        return CopilotReply("\n".join(lines), "offline", tools_used=["list_available_drivers"], data=d)

    async def _answer_loads(self, status: str) -> CopilotReply:
        d = await self.tools.list_loads(status=status)
        title = "Pending loads awaiting dispatch" if status == "pending" else "Active loads"
        lines = [f"### {title} ({d['count']})", "", "| Load | Lane | Pickup | Priority | Status |", "|---|---|---|---|---|"]
        lines += [f"| {l['load_number']} | {l['lane']} | {_fmt_dt(l['pickup'])} | {l['priority']} | {l['status'].replace('_', ' ')} |"
                  for l in d["loads"]]
        if status == "pending" and d["loads"]:
            lines.append(f"\nTry: _“recommend a driver for {d['loads'][0]['load_number']}”_")
        return CopilotReply("\n".join(lines), "offline", tools_used=["list_loads"], data=d)

    async def _answer_driver(self, name: str) -> CopilotReply:
        d = await self.tools.get_driver(name)
        if "error" in d:
            return CopilotReply(d["error"], "offline", tools_used=["get_driver"])
        lines = [f"### {d['name']} — {d['availability'].replace('_', ' ')}",
                 f"- **Location:** {d['location']} (home base {d['home_base']})",
                 f"- **HOS remaining:** drive **{d['hos_drive_h']:.1f} h** / 11 · duty {d['hos_duty_h']:.1f} h / 14 · cycle {d['hos_cycle_h']:.1f} h / 70",
                 f"- **Safety:** {d['safety_score']:.0f} · **On-time:** {d['on_time_rate']:.0%} · **HOS violations:** {d['hos_violations']}",
                 f"- **Performance:** {d['performance']['score']} ({d['performance']['tier']})"]
        if d["hos_drive_h"] < 1 or d["hos_duty_h"] < 1:
            lines.append("\n⛔ **Cannot drive now:** the 11-hour driving or 14-hour duty limit is reached. "
                         "A 10-consecutive-hour off-duty break is required before driving again (49 CFR 395.3).")
        elif d["hos_drive_h"] < 4:
            lines.append("\n⚠️ Limited hours left — suitable only for short or local loads today.")
        if d["current_load"]:
            l = d["current_load"]
            lines.append(f"\n**Current load:** {l['load_number']} {l['lane']} ({l['progress_pct']}% complete)")
        return CopilotReply("\n".join(lines), "offline", tools_used=["get_driver"], data=d)

    async def _answer_summary(self) -> CopilotReply:
        s = await self.tools.fleet_summary()
        k = s["kpis"]
        on_time = f"{k['on_time_rate_30d']:.0%}" if k["on_time_rate_30d"] is not None else "—"
        lines = ["### Fleet operations brief",
                 f"- **Active loads:** {k['active_loads']} ({k['in_transit']} in transit) · **Pending:** {k['pending_loads']}",
                 f"- **Revenue (30d):** ${k['revenue_30d']:,.0f} at ${k['rate_per_mile_30d']:.2f}/mi · **On-time:** {on_time}",
                 f"- **Fleet utilisation:** {k['fleet_utilization']:.0%} · **Available:** {k['available_drivers']} drivers, {k['available_trucks']} trucks",
                 f"- **Open incidents:** {k['open_incidents']} ({k['critical_incidents']} high/critical)"]
        if s["alerts"]:
            lines += ["", "**Needs attention:**"] + [f"- {a['title']}" for a in s["alerts"][:5]]
        return CopilotReply("\n".join(lines), "offline", tools_used=["fleet_summary"], data=s)

    async def _answer_knowledge(self, message: str) -> CopilotReply:
        hits = (await self.tools.search_knowledge_base(message))["results"]
        if not hits:
            return CopilotReply(
                "I couldn't find that in the fleet data or the knowledge base. Try asking about a load "
                "(e.g. *“ETA for FM-100020”*), drivers, maintenance, fuel, incidents, routes or HOS rules.",
                "offline", tools_used=["search_knowledge_base"])
        top = hits[0]
        lines = [f"### {top['title']}", top["text"]]
        if len(hits) > 1:
            lines += ["", "**Related guidance:**"] + [f"- {h['title']}" for h in hits[1:3]]
        sources = [{"title": h["title"], "source": h["source"]} for h in hits[:3]]
        return CopilotReply("\n".join(lines), "offline", tools_used=["search_knowledge_base"], sources=sources)
