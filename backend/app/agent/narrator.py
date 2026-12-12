"""Report writer + light helper tasks. The narrator may only use numbers present in the facts; output is verified."""
import json
from .llm import llm, extract_json
from .guard import brief, unverified, numbers_in

SECTIONS = ["title", "introduction", "data_understanding", "data_cleaning", "eda_analysis", "recommendations_section", "limitations"]

def _text(v):
    """Models sometimes return lists/dicts for a section; render them as readable text, never as Python/JSON repr."""
    if isinstance(v, str): return v.strip()
    if isinstance(v, dict):
        if "title" in v: return f"{v['title']}: {v.get('reasoning', v.get('text', ''))}".strip(": ")
        return "; ".join(f"{k}: {_text(x)}" for k, x in v.items())
    if isinstance(v, (list, tuple)):
        items = [_text(x) for x in v if x not in (None, "")]
        return "\n".join(f"{i}. {t}" for i, t in enumerate(items, 1)) if len(items) > 1 else (items[0] if items else "")
    return "" if v is None else str(v)

def _system(lang):
    L = "Arabic (professional Modern Standard Arabic, Western digits 0-9, keep column names and technical terms as in the data)" if lang == "AR" else "English"
    return f"""You write board-ready executive analytics reports for senior business leaders. Language: {L}.
AUDIENCE AND TONE: precise, calm, commercially literate, concise, and decision-oriented. Avoid marketing language, filler, generic praise, and unsupported certainty.
EVIDENCE: Use ONLY facts and evidence included in FACTS. Never invent, estimate, or calculate a new number. Every displayed number must be present in FACTS (rounding is allowed). Do not introduce external benchmarks or assumed business targets.
INTERPRETATION: Separate observed results from possible explanations. Correlation is not causation. Do not claim a driver, root cause, improvement, risk, or business impact unless the evidence supports it. State when a pattern is descriptive rather than causal.
RECOMMENDATIONS: Make each recommendation specific to an observed finding. Explain why it matters and what should be checked or done next. Do not promise an outcome or quantify an expected benefit unless FACTS explicitly supports it.
DATA QUALITY: Describe cleaning steps exactly as listed in cleaning_audit. Never claim a pending, rejected, or unapproved change was applied. Explain material missingness, outliers, ambiguous date parsing, and row/totals drift when present.
FORECASTS: Always qualify forecasts using their backtest and reliability. Never describe a low-reliability forecast as a dependable projection.
STRUCTURE: Avoid repeating the same caveat in multiple sections. Keep the executive summary focused on the most decision-relevant findings. Use clear paragraphs or numbered lists, not dense blocks.
FORMAT: Every JSON value must be a plain string (use line breaks and "1." numbering for lists, never nested JSON). Return ONLY JSON with string keys: {", ".join(SECTIONS)}."""

def build_report(s, lang="EN"):
    key = (lang, s.findings_version, s.data_version)
    if key in s.report_cache: return s.report_cache[key]
    if not s.findings: raise ValueError("no findings yet - run the analysis first")
    facts_obj = brief(s)
    facts = json.dumps(facts_obj, default=str, ensure_ascii=False)[:20000]
    # Validate only against the exact fact sheet supplied to the narrator, not unrelated or stale evidence.
    pool = {value for value, _decimals in numbers_in(facts)}
    msgs = [{"role": "system", "content": _system(lang)}, {"role": "user", "content": "FACTS:\n" + facts}]
    rep, bad = {}, []
    for attempt in range(2):
        m = llm.chat("narrator", msgs, max_tokens=3500)
        rep = {k: _text(v) for k, v in (extract_json(m["content"]) or {}).items()}
        bad = [(k, unverified(str(rep.get(k, "")), pool)) for k in SECTIONS]; bad = [(k, b) for k, b in bad if b]
        if not bad and all(k in rep for k in SECTIONS[:-1]): break
        msgs += [{"role": "assistant", "content": m["content"]},
                 {"role": "user", "content": "Fix this: " + (f"these numbers are not in FACTS: {bad}. " if bad else "") +
                  "Return the complete JSON again using only numbers from FACTS, with all sections."}]
    out = {**{k: str(rep.get(k, "")) for k in SECTIONS}, "lang": lang,
           "warnings": [f"unverified numbers in '{k}': {b}" for k, b in bad]}
    s.report_cache[key] = out
    return out

def suggest_questions(s, n=4):
    from .tools import profile_dataset
    prof = profile_dataset(s)
    msgs = [{"role": "system", "content": "You are a senior data analyst. Given a dataset schema, propose sharp business questions "
             'answerable from it. Return ONLY JSON: {"questions":["..."]}. Same language as the goal if given, else English.'},
            {"role": "user", "content": json.dumps({"goal": s.goal, "n": n, "schema": prof["schema"], "rows": prof["rows"]}, ensure_ascii=False)}]
    m = llm.chat("helper", msgs, max_tokens=700)
    return (extract_json(m["content"]) or {}).get("questions", [])[:n]