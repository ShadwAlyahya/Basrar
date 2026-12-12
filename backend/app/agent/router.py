"""Agent HTTP API. Every route requires a signed identity (user or guest) and only ever touches sessions that identity owns.

Analysis lifecycle:  begin_run -> (AI | rule-based) -> end_run.  A failed or interrupted re-run can never blank the dashboard:
the last completed analysis is kept (``Session.last_good``) and shown flagged as stale. AI problems (quota, outage, unverifiable
output) degrade to the rule-based engine for /run, /approvals AND /chat; the report is always built from saved findings."""
import io
import logging
import math
import re
import time
from typing import Union

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core import settings
from app.core.principal import Principal, get_principal, rate_limit
from . import agent, narrator, offline, offline_chat, persistence
from .persistence import SessionIntegrityError
from .guard import trim
from .ingest import IngestError, parse_upload
from .llm import LLMError
from .results import build_snapshot
from .state import SESSIONS, new_session, STATUS_RUNNING, STATUS_FAILED

log = logging.getLogger("basrar")
router = APIRouter(prefix="/agent", tags=["agent"])
_AR = re.compile(r"[\u0600-\u06FF]")
DEFAULT_GOAL = {
    "EN": "General business performance review: key metrics, segment comparison, trends and period changes, anomalies, and data quality.",
    "AR": "مراجعة عامة لأداء الأعمال: المؤشرات الرئيسية ومقارنة الشرائح والاتجاهات وتغيرات الفترات والقيم الشاذة وجودة البيانات.",
}


def _clean_json(val):
  if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
    return None
  if isinstance(val, dict):
    return {k: _clean_json(v) for k, v in val.items()}
  if isinstance(val, (list, tuple)):
    return [_clean_json(x) for x in val]
  return val


def _lang(requested, text=""):
  if requested in ("EN", "AR"):
    return requested
  return "AR" if _AR.search(text or "") else "EN"


def _get(sid, p):
  """Return the caller's session (loading it from disk after a restart). Foreign or unknown ids both give 404: existence is not revealed."""
  try:
    s = SESSIONS.get(sid) or persistence.load(sid)
  except SessionIntegrityError as e:
    # Ownership is not known without loading, so this reveals nothing about content; the saved files are left untouched for inspection.
    log.error("integrity failure restoring session %s: %s", sid, e)
    raise HTTPException(409, str(e))
  if s is None:
    raise HTTPException(404, "session not found")
  if s.owner_id is not None and getattr(p, "id", None) != s.owner_id:
    raise HTTPException(404, "session not found")
  s.touch()
  return s


def _guarded(s, fn, *a, **k):
  if not s.lock.acquire(blocking=False):
    raise HTTPException(409, "the agent is still working on this session")
  try:
    return _clean_json(fn(*a, **k))
  except LLMError as e:
    raise HTTPException(503, f"LLM unavailable: {e}")
  except HTTPException:
    raise
  except Exception:
    log.exception("unexpected error in session %s", s.id)
    if s.status == STATUS_RUNNING:
      s.status = STATUS_FAILED      # never leave a session stuck "running"; the last completed result stays available
    persistence.save_state(s)
    raise HTTPException(500, "Something went wrong while processing this request. Your previous results are unchanged.")
  finally:
    s.lock.release()


def _fallback_report(s, lang: str):
  """Build a complete, evidence-derived report without calling any LLM."""
  f = s.view()["findings"] or {}
  ar = lang == "AR"

  def numbered(items, render):
    return "\n".join(f"{i}. {render(item)}" for i, item in enumerate(items, 1))

  insights = f.get("insights", []) if isinstance(f.get("insights", []), list) else []
  recommendations = f.get("recommendations", []) if isinstance(f.get("recommendations", []), list) else []
  kpis = f.get("kpis", []) if isinstance(f.get("kpis", []), list) else []
  caveats = f.get("caveats", []) if isinstance(f.get("caveats", []), list) else []

  kpi_text = numbered(kpis, lambda k: f"{k.get('title', '')}: {k.get('value', '')}".strip(": "))
  tier_label = {"limited": "محدودة الثقة" if ar else "limited confidence", "exploratory": "استكشافي" if ar else "exploratory"}
  def render_insight(x):
    if not isinstance(x, dict): return str(x)
    out = x.get("text", "")
    if x.get("confidence") in tier_label: out += f" [{tier_label[x['confidence']]}]"
    if x.get("interpretation"): out += f" {x['interpretation']}"
    if x.get("limitations"): out += (" القيود: " if ar else " Limitations: ") + x["limitations"]
    return out
  insights_text = numbered(insights, render_insight)
  recs_text = numbered(recommendations, lambda r: f"{r.get('title', '')}: {r.get('reasoning', '')}".strip(": "))
  not_possible = (f.get("coverage") or {}).get("not_possible") or []
  not_possible_text = "\n".join(f"{x.get('analysis')}: {x.get('reason')}" for x in not_possible)

  op_names = {
      "strip_whitespace": "إزالة المسافات الزائدة" if ar else "Trim whitespace",
      "parse_dates": "تحويل التواريخ" if ar else "Parse dates",
      "cast_numeric": "تحويل القيم إلى أرقام" if ar else "Convert values to numeric",
      "drop_duplicates": "إزالة السجلات المكررة" if ar else "Remove duplicate rows",
      "impute": "تعويض القيم المفقودة" if ar else "Impute missing values",
      "drop_missing_rows": "حذف الصفوف ذات القيم المفقودة" if ar else "Remove rows with missing values",
      "cap_outliers": "تقييد القيم المتطرفة" if ar else "Cap outliers",
  }
  applied = [a for a in (s.audit or []) if a.get("approved_by") and a.get("decision") != "rejected" and "rows_after" in a]
  def render_audit(a):
    label = op_names.get(a.get("op"), a.get("op", ""))
    column = a.get("params", {}).get("column")
    detail = f" — {column}" if column else ""
    rows_label = "صف" if ar else "rows"
    return f"{label}{detail} ({a.get('rows_before', '?')} → {a.get('rows_after', '?')} {rows_label})"
  cleaning = numbered(applied, render_audit)
  if not cleaning:
    cleaning = "لم تُطبّق أي تغييرات على البيانات." if ar else "No data changes were applied."

  columns = list(map(str, s.work.columns))
  column_list = ", ".join(columns[:20])
  if len(columns) > 20:
    column_list += (f"، و{len(columns) - 20} أعمدة أخرى" if ar else f", and {len(columns) - 20} more columns")
  understanding = (
      f"الصفوف الأصلية: {len(s.original)}؛ الصفوف الحالية: {len(s.work)}؛ عدد الأعمدة: {len(columns)}. الأعمدة: {column_list}."
      if ar else
      f"Original rows: {len(s.original)}; current rows: {len(s.work)}; columns: {len(columns)}. Fields: {column_list}."
  )
  quality_notes = "\n".join(str(x) for x in s.metrics.get("offline_notes", []) if x)
  limitations = numbered(caveats, str)
  offline_note = "أُنشئ هذا التقرير دون استخدام نموذج ذكاء اصطناعي؛ التحليل مبني على قواعد وإحصاءات حتمية، وقد تكون الرؤى أقل عمقًا من وضع الوكيل الذكي." if ar else "This report was generated without an AI model. Findings are based on deterministic rules and statistics and may be less nuanced than AI-assisted analysis."
  np_head = ("تحليلات لم تُنفَّذ لأن البيانات لا تدعمها:" if ar else "Analyses not performed because the data does not support them:") if not_possible_text else ""
  limitations = "\n".join(x for x in [limitations, quality_notes, np_head, not_possible_text, offline_note] if x)

  return _clean_json({
      "title": f"تقرير بصرار التحليلي — {s.filename or s.id}" if ar else f"Basrar Analytics Report — {s.filename or s.id}",
      "introduction": f.get("summary") or ("اكتمل التحليل باستخدام المحرك القائم على القواعد." if ar else "Analysis completed using the rule-based engine."),
      "data_understanding": understanding,
      "data_cleaning": cleaning,
      "eda_analysis": "\n\n".join(x for x in [kpi_text, insights_text] if x) or ("لا توجد نتائج استكشافية مسجلة." if ar else "No exploratory findings were recorded."),
      "recommendations_section": recs_text or ("لم تُسجّل توصيات." if ar else "No recommendations were recorded."),
      "limitations": limitations,
      "lang": lang,
      "warnings": [offline_note],
      "structured": build_snapshot(s),
  })


class Goal(BaseModel):
  goal: str = Field("", max_length=2000)
  offline: bool = False  # force the rule-based engine (no AI)
  lang: str | None = None  # UI language; used for the rule-based engine's wording
  rerun: bool = False  # explicit request to analyse again; without it an existing analysis is returned, never recomputed


class Decisions(BaseModel):
  decisions: dict[str, Union[bool, dict]]  # true / false / {"method": "mean"} (edited approval)
  lang: str | None = None


class Msg(BaseModel):
  message: str = Field(..., min_length=1, max_length=2000)
  lang: str | None = None


# ---------------------------------------------------------------------------------------------------- analysis flow
def _offline_after_ai(s, goal, lang, reason):
  """AI was unavailable or did not finish: complete the SAME session with the rule-based engine (the AI's cleaning decisions stay)."""
  s.metrics["offline"] = True
  s.metrics["fallback_reason"] = (reason or "")[:300]
  s.pending = {}
  r = offline.run_offline(s, goal, lang)
  r["fallback_reason"] = s.metrics["fallback_reason"]
  return r


def _settle(s, r):
  """Close the run: lifecycle status, last-good snapshot, durable save."""
  if s.findings:
    s.findings.setdefault("lang", s.metrics.get("lang", "EN"))      # the language the findings were written in (lets the UI offer a re-run in another)
  s.end_run()
  persistence.save_state(s)
  r["session_status"] = s.status
  r["has_results"] = s.has_results
  if s.metrics.get("offline") and not s.metrics.get("offline_forced") and s.metrics.get("fallback_reason"):
    r.setdefault("fallback_reason", s.metrics["fallback_reason"])      # still true after the user approves cleaning
  return r


def _run_or_fallback(s, g):
  lang = _lang(g.lang, g.goal)
  goal = (g.goal or "").strip() or DEFAULT_GOAL[lang]  # an upload with no objective starts with a sensible default
  s.goal = goal
  s.begin_run()
  s.metrics["lang"] = lang
  s.metrics["offline_forced"] = bool(g.offline)
  if g.offline:
    s.metrics["offline"] = True
    return _settle(s, offline.run_offline(s, goal, lang))
  s.metrics["offline"] = False  # a new AI run clears any previous offline marker
  s.metrics.pop("fallback_reason", None)
  try:
    r = agent.run(s, f"Analyze this dataset. Business goal: {goal}")
  except LLMError as e:  # all AI providers down / out of quota -> degrade gracefully, keep going
    return _settle(s, _offline_after_ai(s, goal, lang, str(e)))
  if r.get("status") in ("done", "max_steps") and not s.findings and not s.pending:
    # HTTP 200 is not "analysis complete": the AI stopped without verified findings, so the engine finishes the job.
    r = _offline_after_ai(s, goal, lang, "The AI stopped before producing verified findings.")
  return _settle(s, r)


def _resume_or_fallback(s, decisions, lang):
  s.status = STATUS_RUNNING
  s.metrics["lang"] = s.metrics.get("lang") or lang
  if s.metrics.get("offline"):
    return _settle(s, offline.resume_offline(s, decisions))
  try:
    r = agent.resume_after_decisions(s, decisions)
  except LLMError as e:
    # decisions were already applied to the data; finish with the rule-based engine rather than losing the analysis
    return _settle(s, _offline_after_ai(s, s.goal, s.metrics["lang"], str(e)))
  if r.get("status") in ("done", "max_steps") and not s.findings and not s.pending:
    r = _offline_after_ai(s, s.goal, s.metrics["lang"], "The AI stopped before producing verified findings.")
  return _settle(s, r)


def _chat(s, message, lang):
  reason = None
  if s.metrics.get("offline_forced"):
    r = offline_chat.answer(s, message, lang)
  else:
    try:
      r = agent.run(s, message, "chat")
      v = r.get("verification") or {}
      if r.get("status") != "done" or not (r.get("message") or "").strip():
        reason = "The AI did not return an answer."
        r = offline_chat.answer(s, message, lang)
      elif not v.get("ok", True):
        alt = offline_chat.answer(s, message, lang)  # an answer with unverifiable numbers is replaced by one computed from the data
        if alt.get("intent") and alt["verification"]["ok"]:
          reason = "The AI answer contained numbers that could not be verified, so it was replaced by a computed answer."
          r = alt
    except LLMError as e:
      reason = str(e)
      r = offline_chat.answer(s, message, lang)
  if reason:
    r["fallback_reason"] = reason[:300]
  s.chat_log.append({"role": "user", "text": message})
  s.chat_log.append({"role": "assistant", "text": r.get("message", ""), "verification": r.get("verification"), "sources": r.get("sources", []), "engine": r.get("engine", "ai")})
  del s.chat_log[:-100]
  persistence.save_state(s)
  return r


# ---------------------------------------------------------------------------------------------------- routes
@router.get("/limits")
def limits(p: Principal = Depends(get_principal)):
  used = len(persistence.list_for(p.id)) if p.is_guest else None
  return {"kind": p.kind, "max_upload_mb": settings.GUEST_MAX_UPLOAD_MB if p.is_guest else settings.USER_MAX_UPLOAD_MB,
          "analyses_used": used, "analyses_allowed": settings.GUEST_MAX_ANALYSES if p.is_guest else None, "history_kept": not p.is_guest,
          "retention_hours": settings.GUEST_RETENTION_HOURS if p.is_guest else None,
          "retention_days": None if p.is_guest else settings.USER_RETENTION_DAYS}


@router.post("/sessions")
async def create(file: UploadFile = File(...), p: Principal = Depends(get_principal)):
  rate_limit(p.id, "upload")
  cap_mb = settings.GUEST_MAX_UPLOAD_MB if p.is_guest else settings.USER_MAX_UPLOAD_MB
  if p.is_guest and len(persistence.list_for(p.id)) >= settings.GUEST_MAX_ANALYSES:
    raise HTTPException(403, f"Guest accounts can run {settings.GUEST_MAX_ANALYSES} analyses. Create a free account to continue.")
  raw = await file.read(cap_mb * 1024 * 1024 + 1)
  if len(raw) > cap_mb * 1024 * 1024:
    raise HTTPException(413, f"The file is larger than the {cap_mb}MB limit for {'guest' if p.is_guest else 'your'} accounts.")
  try:
    df = parse_upload(raw, file.filename or "")
  except IngestError as e:
    raise HTTPException(400, str(e))
  s = new_session(df, file.filename or "upload", owner_id=p.id, raw=raw)
  persistence.save_original(s, raw)
  return _clean_json({
      "session_id": s.id,
      "rows": len(df),
      "columns": list(df.columns),
      "preview": df.head(20).astype(str).to_dict("records"),
  })


@router.get("/history")
def history(p: Principal = Depends(get_principal)):
  if p.is_guest:
    return []  # guests have no saved history by design (see /limits)
  return _clean_json(persistence.list_for(p.id))


@router.delete("/sessions/{sid}")
def delete_session(sid: str, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  persistence.delete(s.id)
  return {"deleted": True}


@router.post("/sessions/{sid}/suggest")
def suggest(sid: str, g: Goal, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  rate_limit(p.id, "run")
  s.goal = g.goal or s.goal
  return {"questions": _guarded(s, narrator.suggest_questions, s)}


@router.post("/sessions/{sid}/run")
def run(sid: str, g: Goal, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  if not g.rerun:
    # Reopening an analysis, a page refresh or a double click must never start a second analysis or repeat an operation.
    if s.pending:
      return _clean_json({"status": "needs_approval", "mode": "offline" if s.metrics.get("offline") else "ai", "pending": list(s.pending.values()),
                          "message": "This analysis is waiting for your approval.", "already_in_progress": True, "session_status": s.status, "has_results": s.has_results})
    if s.has_results and s.status != STATUS_RUNNING:
      return _clean_json({"status": "done", "findings_ready": bool(s.findings), "message": "This session is already analysed.", "already_analysed": True,
                          "session_status": s.status, "has_results": True})
  rate_limit(p.id, "run")
  return _guarded(s, _run_or_fallback, s, g)


@router.get("/sessions/{sid}/pending")
def pending(sid: str, p: Principal = Depends(get_principal)):
  return _clean_json(list(_get(sid, p).pending.values()))


@router.post("/sessions/{sid}/approvals")
def approve(sid: str, d: Decisions, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  if not any(k in s.pending for k in d.decisions):
    # a repeated submission (double click, retry after a timeout): the operations were already decided, so apply nothing again
    return _clean_json({"status": "needs_approval" if s.pending else "done", "pending": list(s.pending.values()), "already_applied": True,
                        "session_status": s.status, "has_results": s.has_results, "findings_ready": bool(s.findings)})
  return _guarded(s, _resume_or_fallback, s, d.decisions, _lang(d.lang))


@router.post("/sessions/{sid}/chat")
def chat(sid: str, m: Msg, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  rate_limit(p.id, "chat")
  return _guarded(s, _chat, s, m.message.strip(), _lang(m.lang, m.message))


@router.get("/sessions/{sid}/chat")
def chat_history(sid: str, p: Principal = Depends(get_principal)):
  return _clean_json(_get(sid, p).chat_log)


@router.get("/sessions/{sid}/report")
def report(sid: str, lang: str = Query("EN", pattern="^(EN|AR)$"), p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  if not s.view()["findings"]:
    raise HTTPException(409, "no findings yet - run the analysis first")
  # Reports are built from SAVED findings. AI narration is optional polish and never a requirement.
  use_ai_narrator = s.findings and s.findings.get("mode") != "offline" and not s.metrics.get("offline")
  if not use_ai_narrator:
    return _fallback_report(s, lang)
  try:
    r = _guarded(s, narrator.build_report, s, lang)
    r["structured"] = _clean_json(build_snapshot(s))
    return r
  except ValueError:
    return _fallback_report(s, lang)
  except HTTPException as e:
    if e.status_code in (503, 409):
      return _fallback_report(s, lang)
    raise


@router.get("/sessions/{sid}/audit")
def audit(sid: str, p: Principal = Depends(get_principal)):
  return _clean_json(_get(sid, p).audit)


@router.get("/sessions/{sid}/metrics")
def metrics(sid: str, p: Principal = Depends(get_principal)):
  m = dict(_get(sid, p).metrics)
  m["elapsed_s"] = round(time.time() - m.pop("started", time.time()), 1)
  m["recent_tools"] = [{"name": t["name"], "status": t["status"]} for t in m.pop("tool_log", [])[-8:]]
  return _clean_json(m)


@router.get("/sessions/{sid}/evidence/{eid}")
def evidence(sid: str, eid: str, p: Principal = Depends(get_principal)):
  e = _get(sid, p).evidence.get(eid)
  if not e:
    raise HTTPException(404, "evidence not found")
  return _clean_json({"id": eid, "tool": e["tool"], "args": e["args"], "result": trim(e["result"], 40)})


def _csv_safe(df):
  """Spreadsheet formula-injection guard: text cells that would be executed as formulas are prefixed with an apostrophe."""
  out = df.copy()
  for c in out.columns:
    if not (pd.api.types.is_numeric_dtype(out[c]) or pd.api.types.is_bool_dtype(out[c]) or pd.api.types.is_datetime64_any_dtype(out[c])):
      out[c] = out[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "@") else v)
  return out


@router.get("/sessions/{sid}/cleaned.csv")
def cleaned(sid: str, p: Principal = Depends(get_principal)):
  buf = io.StringIO()
  _csv_safe(_get(sid, p).work).to_csv(buf, index=False)
  return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=cleaned.csv"})


@router.get("/sessions/{sid}/dashboard")
def dashboard(sid: str, p: Principal = Depends(get_principal)):
  s = _get(sid, p)
  snap = build_snapshot(s)
  q = snap["quality"]
  by = lambda key: "; ".join(f"{i['column'] or 'all'}: {i['after']}" for i in q["items"] if i["key"] == key and i["after"]) or "none"
  snap.update({
      "ai_insights": snap["summary"],  # legacy keys kept for older clients
      "cleaning_report": {"missing_values": by("missing"), "duplicates": by("duplicates"),
                          "outliers": "; ".join(f"{f['column']}: {f['count']}" for f in q["flagged_not_changed"] if f["type"] == "outliers_iqr") or "none"},
      "chat_log": s.chat_log,
      "goal": s.goal,
  })
  return _clean_json(snap)
