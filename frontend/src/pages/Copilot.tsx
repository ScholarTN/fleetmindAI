import clsx from "clsx";
import { Bot, BookOpen, Mic, MicOff, Send, Sparkles, Trash2, Volume2, VolumeX, Wrench } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { ChatMessage, Load, Page } from "@/api/types";
import { Badge, PageHeader } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";

const STORE = "fm-chat";
const TOOL_LABEL: Record<string, string> = {
  fleet_summary: "Fleet summary", list_available_drivers: "Available drivers", get_driver: "Driver lookup",
  list_loads: "Load search", get_load: "Load lookup", recommend_drivers_for_load: "AI dispatch engine",
  predict_eta: "ETA prediction", at_risk_loads: "Delivery risk", maintenance_forecast: "Predictive maintenance",
  recent_incidents: "Incidents", fuel_analytics: "Fuel analytics", driver_leaderboard: "Driver performance",
  optimize_route: "Route optimizer", available_equipment: "Equipment", search_knowledge_base: "Knowledge base",
};

interface SpeechRec { start(): void; stop(): void; onresult: (e: any) => void; onend: () => void; lang: string; interimResults: boolean }
const SpeechRecognition: (new () => SpeechRec) | undefined =
  (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition;

function speak(text: string) {
  if (!("speechSynthesis" in window)) return;
  const plain = text.replace(/[#*_`|>-]/g, " ").replace(/\s+/g, " ").slice(0, 600);
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(plain), { rate: 1.05 }));
}

export default function Copilot() {
  const { user } = useAuth();
  const { data: status } = useApi<{ provider: string; model: string; llm_enabled: boolean; tools: string[]; knowledge_documents: number }>(["ai-status"], "/ai/status");
  const { data: pending } = useApi<Page<Load>>(["loads", "pending-sample"], "/loads?status=pending&limit=1");
  const { data: moving } = useApi<Page<Load>>(["loads", "transit-sample"], "/loads?status=in_transit&limit=1");
  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    try { return JSON.parse(sessionStorage.getItem(STORE) ?? "[]"); } catch { return []; }
  });
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [voice, setVoice] = useState(false);
  const rec = useRef<SpeechRec | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    try { sessionStorage.setItem(STORE, JSON.stringify(messages.filter((m) => !m.pending).slice(-30))); } catch { /* ignore */ }
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const suggestions = [
    "Give me today's operations briefing",
    pending?.items[0] ? `Recommend a driver for ${pending.items[0].load_number}` : "Which loads still need a driver?",
    moving?.items[0] ? `What's the ETA for ${moving.items[0].load_number}?` : "Which loads are at risk of being late?",
    "Which trucks are most likely to break down?",
    "Optimize a route from Chicago through Dallas, Memphis and Atlanta",
    "What are the FMCSA 30-minute break rules?",
    "Who are our top performing drivers?",
    "Where are we losing money on fuel?",
  ];

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || busy) return;
    setInput("");
    const history = messages.filter((m) => !m.pending).map(({ role, content }) => ({ role, content }));
    setMessages((m) => [...m, { role: "user", content: message }, { role: "assistant", content: "", pending: true }]);
    setBusy(true);
    try {
      const r = await api<{ response: string; provider: string; model: string | null; tools_used: string[]; sources: { title: string; source: string }[] }>(
        "/ai/chat", { method: "POST", json: { message, history: history.slice(-10) } });
      setMessages((m) => [...m.slice(0, -1), { role: "assistant", content: r.response, provider: r.provider, model: r.model, tools_used: r.tools_used, sources: r.sources }]);
      if (voice) speak(r.response);
    } catch (e) {
      setMessages((m) => [...m.slice(0, -1), { role: "assistant", content: `⚠️ ${(e as Error).message}` }]);
    } finally {
      setBusy(false);
    }
  };

  const toggleMic = () => {
    if (!SpeechRecognition) return;
    if (listening) { rec.current?.stop(); return; }
    const r = new SpeechRecognition();
    r.lang = "en-US";
    r.interimResults = true;
    r.onresult = (e) => {
      const transcript = Array.from(e.results as ArrayLike<any>).map((x: any) => x[0].transcript).join("");
      setInput(transcript);
      if (e.results[e.results.length - 1].isFinal) { r.stop(); send(transcript); }
    };
    r.onend = () => setListening(false);
    rec.current = r;
    setListening(true);
    r.start();
  };

  return (
    <div className="flex h-[calc(100vh-7.5rem)] flex-col">
      <PageHeader title="AI Copilot" icon={<Bot className="h-5 w-5" />}
        subtitle="Ask about loads, drivers, compliance, maintenance or routes. Answers come from live fleet data and company policy."
        actions={<>
          {status && <Badge tone={status.llm_enabled ? "brand" : "accent"} dot>{status.llm_enabled ? `${status.provider} · ${status.model}` : "Offline intelligence engine"}</Badge>}
          <button className="btn-ghost py-1.5 text-xs" onClick={() => setVoice(!voice)} title="Read answers aloud">
            {voice ? <Volume2 className="h-4 w-4 text-brand" /> : <VolumeX className="h-4 w-4" />} Voice
          </button>
          {messages.length > 0 && <button className="btn-ghost py-1.5 text-xs" onClick={() => setMessages([])}><Trash2 className="h-4 w-4" /> Clear</button>}
        </>} />

      <div className="card flex min-h-0 flex-1 flex-col">
        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="mx-auto flex max-w-3xl flex-col items-center py-8 text-center">
              <div className="grid h-16 w-16 place-items-center rounded-3xl bg-gradient-to-br from-brand to-accent shadow-glow"><Sparkles className="h-7 w-7 text-white" /></div>
              <h2 className="mt-5 text-2xl font-bold">How can I help, {user?.full_name.split(" ")[0]}?</h2>
              <p className="mt-2 max-w-lg text-sm text-muted">
                I can use {status?.tools.length ?? 15} live tools — dispatch scoring, ETA prediction, predictive maintenance, route optimisation —
                and {status?.knowledge_documents ?? 6} policy documents including FMCSA Hours of Service rules.
              </p>
              <div className="mt-8 grid w-full gap-2 sm:grid-cols-2">
                {suggestions.map((s) => (
                  <button key={s} onClick={() => send(s)} className="rounded-xl border border-line bg-elevated/40 px-4 py-3 text-left text-sm transition hover:border-brand/40 hover:bg-elevated">{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={clsx("flex gap-3", m.role === "user" && "justify-end")}>
              {m.role === "assistant" && <div className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand to-accent"><Bot className="h-4 w-4 text-white" /></div>}
              <div className={clsx("max-w-[85%] rounded-2xl px-4 py-3 text-sm",
                m.role === "user" ? "bg-gradient-to-r from-brand/90 to-accent/90 text-white" : "border border-line bg-elevated/50")}>
                {m.pending ? (
                  <div className="flex items-center gap-1.5 py-1">{[0, 1, 2].map((d) => <span key={d} className="h-2 w-2 animate-bounce rounded-full bg-brand" style={{ animationDelay: `${d * 120}ms` }} />)}</div>
                ) : m.role === "user" ? m.content : (
                  <>
                    <div className="prose-chat"><ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown></div>
                    {(m.tools_used?.length || m.sources?.length) ? (
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-line pt-2.5">
                        {m.tools_used?.map((t) => <Badge key={t} tone="brand"><Wrench className="h-3 w-3" />{TOOL_LABEL[t] ?? t}</Badge>)}
                        {m.sources?.map((s) => <Badge key={s.title} tone="accent"><BookOpen className="h-3 w-3" />{s.title.split(" › ").pop()}</Badge>)}
                      </div>
                    ) : null}
                  </>
                )}
              </div>
            </div>
          ))}
          <div ref={bottom} />
        </div>
        <form className="flex items-end gap-2 border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); send(input); }}>
          {SpeechRecognition && (
            <button type="button" onClick={toggleMic} title="Speak your question"
              className={clsx("grid h-11 w-11 shrink-0 place-items-center rounded-xl border transition", listening ? "animate-pulse border-bad/50 bg-bad/15 text-bad" : "border-line text-muted hover:text-ink")}>
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
          )}
          <textarea className="input max-h-40 min-h-11 flex-1 resize-none py-2.5" rows={1} value={input} placeholder={listening ? "Listening…" : "Ask FleetMind anything…"}
            onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }} />
          <button className="btn-primary h-11 w-11 shrink-0 p-0" disabled={busy || !input.trim()} aria-label="Send"><Send className="h-4 w-4" /></button>
        </form>
      </div>
    </div>
  );
}
