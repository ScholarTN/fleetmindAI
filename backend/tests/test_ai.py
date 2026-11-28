from types import SimpleNamespace

from app.ai import copilot as copilot_module
from app.ai.copilot import FleetCopilot
from app.ai.knowledge import knowledge_base
from app.ai.llm import Provider


def test_knowledge_base_finds_hos_rules():
    hits = knowledge_base.search("how long is the 34 hour restart")
    assert hits and "34-Hour Restart" in hits[0]["title"]
    hits = knowledge_base.search("30 minute break")
    assert "30-Minute Break" in hits[0]["title"]


async def _ask(client, headers, message):
    r = await client.post("/ai/chat", json={"message": message}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


async def test_offline_copilot_intents(client, dispatcher, fleet):
    rec = await _ask(client, dispatcher, "Recommend a driver for FM-200001")
    assert rec["tools_used"] == ["recommend_drivers_for_load"] and "Ana Lopez" in rec["response"]
    eta = await _ask(client, dispatcher, "What's the ETA for fm-200002?")
    assert "predict_eta" in eta["tools_used"]
    route = await _ask(client, dispatcher, "Optimize a route from Chicago via Dallas and Atlanta")
    assert route["tools_used"] == ["optimize_route"] and "Chicago, IL" in route["response"]
    driver = await _ask(client, dispatcher, "Why can't Cara Singh drive?")
    assert "Cannot drive now" in driver["response"]
    summary = await _ask(client, dispatcher, "Give me a fleet overview")
    assert summary["tools_used"] == ["fleet_summary"]
    policy = await _ask(client, dispatcher, "What does the sleeper berth provision allow?")
    assert policy["sources"] and policy["provider"] == "offline"


async def test_ai_status_and_knowledge_endpoints(client, admin):
    status = (await client.get("/ai/status", headers=admin)).json()
    assert status["provider"] == "offline" and "recommend_drivers_for_load" in status["tools"]
    docs = (await client.get("/ai/knowledge", headers=admin)).json()
    assert len(docs) >= 6
    r = await client.post("/ai/knowledge/upload", headers=admin,
                          files={"file": ("yard_rules.md", b"# Yard Rules\n## Speed\nYard speed limit is 5 mph.", "text/markdown")})
    assert r.status_code == 200
    hits = (await client.get("/ai/knowledge/search", params={"q": "yard speed limit"}, headers=admin)).json()
    assert hits[0]["source"] == "yard_rules.md"


class FakeCompletions:
    """Simulates an OpenAI-compatible model that calls one tool, then answers."""

    def __init__(self):
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            call = SimpleNamespace(id="call_1", function=SimpleNamespace(name="list_available_drivers", arguments="{}"),
                                   model_dump=lambda: {"id": "call_1", "type": "function",
                                                       "function": {"name": "list_available_drivers", "arguments": "{}"}})
            msg = SimpleNamespace(content=None, tool_calls=[call])
        else:
            tool_msg = next(m for m in kwargs["messages"] if m["role"] == "tool")
            assert "Ana Lopez" in tool_msg["content"]
            msg = SimpleNamespace(content="Ana Lopez is available.", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


async def test_llm_function_calling_loop(db, fleet, monkeypatch):
    fake = FakeCompletions()
    monkeypatch.setattr(copilot_module, "resolve_provider", lambda: Provider("groq", "test-model", None, "k"))
    monkeypatch.setattr(copilot_module, "get_client", lambda p: SimpleNamespace(chat=SimpleNamespace(completions=fake)))
    reply = await FleetCopilot(db).chat("Who is available?")
    assert reply.answer == "Ana Lopez is available."
    assert reply.tools_used == ["list_available_drivers"] and reply.provider == "groq"


async def test_llm_failure_falls_back_to_offline(db, fleet, monkeypatch):
    class Boom:
        async def create(self, **kwargs):
            raise RuntimeError("network down")

    monkeypatch.setattr(copilot_module, "resolve_provider", lambda: Provider("groq", "m", None, "k"))
    monkeypatch.setattr(copilot_module, "get_client", lambda p: SimpleNamespace(chat=SimpleNamespace(completions=Boom())))
    reply = await FleetCopilot(db).chat("Give me a fleet summary")
    assert reply.provider == "offline" and "unreachable" in reply.answer


async def test_breakdown_question_routes_to_maintenance(client, dispatcher, fleet):
    reply = await _ask(client, dispatcher, "Which trucks are most likely to break down?")
    assert reply["tools_used"] == ["maintenance_forecast"]
