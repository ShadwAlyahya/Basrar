"""The real application with a scripted analyst standing in for Gemini (no credentials needed). Touch /tmp/basrar_ai_down to simulate an outage."""
import json, os, time
from app.agent import llm as llm_mod
from app.agent.llm import LLMError
from app.agent.state import SESSIONS
from app.main import app          # noqa: F401  (uvicorn serves this)

FLAG = "/tmp/basrar_ai_down"; STEP = {}
def reply(text="", calls=()):
    return {"content": text, "tool_calls": [{"id": f"c{time.time_ns()}{i}", "name": n, "arguments": json.dumps(a)} for i, (n, a) in enumerate(calls)], "provider": "scripted", "model": "scripted-analyst"}

def chat(role, messages, tools=None, **kw):
    if os.path.exists(FLAG): raise LLMError("503 UNAVAILABLE: simulated provider outage")
    if role == "critic": return reply(json.dumps({"verdict": "approve", "issues": []}))
    s = next((x for x in SESSIONS.values() if x.lock.locked()), None)
    if role == "narrator":
        return reply(json.dumps({"title": "Scripted Executive Report", "introduction": "AI-written introduction for this dataset.", "data_understanding": "The dataset was profiled and cleaned with approval.",
                                 "data_cleaning": "Duplicates were removed after approval.", "eda_analysis": "Regional performance was compared.", "recommendations_section": "Review the leading region.", "limitations": "Scripted analyst used for testing."}))
    if role == "helper": return reply(json.dumps({"questions": ["Which region leads?"]}))
    if s is None: raise LLMError("no active session")
    ev = lambda tool: [k for k, v in s.evidence.items() if v["tool"] == tool][-1]
    chatting = bool(s.findings)
    starts = sum(1 for m in s.messages if m["role"] == "user" and str(m["content"]).startswith("Analyze this dataset"))      # a resume after approval must continue the same run
    users = sum(1 for m in s.messages if m["role"] == "user"); key = (s.id, "chat", users) if chatting else (s.id, "run", starts)
    n = STEP.get(key, 0); STEP[key] = n + 1
    if chatting:
        if n == 0: return reply("", [("aggregate", {"group_by": "Region", "metric": "Sales", "agg": "sum"})])
        top = s.evidence[ev("aggregate")]["result"]["rows"][0]
        return reply(f"By total Sales, {top['name']} leads with {top['value']:,.2f}. (AI analyst)")
    steps = [lambda: reply("", [("profile_dataset", {}), ("detect_issues", {})]),
             lambda: reply("", [("propose_cleaning", {"operation": "drop_duplicates", "params": {}, "reason": "exact duplicate rows"})]),
             lambda: reply("", [("verify_cleaning", {})]),
             lambda: reply("", [("aggregate", {"group_by": "Region", "metric": "Sales", "agg": "sum"}), ("kpi", {"metric": "Sales", "agg": "sum"})]),
             lambda: reply("", [("create_chart", {"evidence_id": ev("aggregate"), "chart_type": "bar", "title": "Sales by Region", "description": "Total sales per region."})]),
             lambda: (lambda top, kp: reply("", [("submit_findings", {"summary": "AI review of sales by region.", "kpis": [{"title": "Total Sales", "value": f"{kp['value']:,.2f}", "evidence_id": ev("kpi"), "icon": "dollar"}],
                      "insights": [{"text": f"{top['name']} leads Sales with {top['value']:,.2f}.", "interpretation": "Shows where sales are earned, not why.", "action": "Compare the leader with other regions on price and mix.",
                                    "evidence_ids": [ev("aggregate")], "claimed_numbers": [round(top["value"], 2)]}],
                      "recommendations": [{"title": "Study the leading region", "reasoning": "Find what the leader does differently."}]})]))(s.evidence[ev("aggregate")]["result"]["rows"][0], s.evidence[ev("kpi")]["result"]),
             lambda: reply("Analysis complete.")]
    return steps[min(n, len(steps) - 1)]()

llm_mod.llm.chat = chat
