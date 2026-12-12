"""Numeric grounding: every number the system shows must be traceable to tool evidence."""
import re, json

_AR = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")

def numbers_in(text):
    out = []
    for m in _NUM.findall(str(text).translate(_AR)):
        raw = m.replace(",", "")
        try: v = float(raw)
        except ValueError: continue
        out.append((v, len(raw.split(".")[1]) if "." in raw else 0))
    return out

def supported(v, dec, pool):
    """Match with rounding tolerance (half a unit of the last written digit); also fraction<->percent."""
    tol = 0.5 * 10 ** (-dec) + 1e-9
    for p in pool:
        t = max(tol, abs(p) * 1e-4)
        if abs(v - p) <= t or abs(v - p * 100) <= t or abs(v * 100 - p) <= t: return True
        # Natural language writes magnitudes next to a direction word ("fell 12.5%" for -12.5). An UNSIGNED written number may match
        # the magnitude of a negative evidence value; an explicitly signed one must still match exactly (handled above).
        if v >= 0 > p and (abs(v + p) <= t or abs(v + p * 100) <= t or abs(v * 100 + p) <= t): return True
    return False

def unverified_pairs(text, pool):
    """Like ``unverified`` but keeps the written precision: [(value, decimals), ...]."""
    bad = []
    for v, dec in numbers_in(text):
        if dec == 0 and (abs(v) < 10 or 1900 <= v <= 2100): continue      # list numbers / years
        if not supported(v, dec, pool): bad.append((v, dec))
    return bad

def unverified(text, pool):
    return [v for v, _ in unverified_pairs(text, pool)]

_CALC_OPS = {"diff": lambda a, b: a - b, "sum": lambda a, b: a + b,
             "pct_change": lambda a, b: (a - b) / b * 100 if b else None,
             "ratio": lambda a, b: a / b if b else None, "share_pct": lambda a, b: a / b * 100 if b else None,
             "pct_points": lambda a, b: a - b, "mean": lambda a, b: (a + b) / 2}

def recompute_calc(ev):
    """Re-derive a recorded calc from its op and inputs. Returns True only when the stored result is reproducible."""
    r = ev.get("result", {})
    fn = _CALC_OPS.get(r.get("op"))
    if not fn or r.get("a") is None or r.get("b") is None or r.get("result") is None: return False
    want = fn(float(r["a"]), float(r["b"]))
    return want is not None and abs(want - float(r["result"])) <= max(2e-3, abs(want) * 1e-5)   # only 4-decimal storage rounding is tolerated

def find_derivation(s, value, dec):
    """Find a registered, fresh, reproducible ``calc`` evidence that produces ``value``.
    The number is accepted ONLY if its derivation was recorded (op, inputs with provenance) and still recomputes."""
    for eid, e in s.evidence.items():
        if e.get("tool") != "calc" or e.get("data_version") != s.data_version: continue
        r = e["result"]
        if r.get("result") is None or not supported(value, dec, {float(r["result"])}): continue
        if not recompute_calc(e): continue
        args = e.get("args", {})
        if all(args.get(k) in s.evidence for k in ("a_evidence", "b_evidence")): return eid
    return None

def evidence_pool(s, ids):
    nums = set()
    for e in ids:
        if e in s.evidence: nums.update(v for v, _ in numbers_in(json.dumps(s.evidence[e]["result"])))
    return nums

def fact_pool(s):
    nums = evidence_pool(s, list(s.evidence))
    nums.update([len(s.original), len(s.work), s.original.shape[1], s.work.shape[1]])
    for a in s.audit: nums.update(v for v, _ in numbers_in(json.dumps(a, default=str)))
    return nums

def trim(o, n=25):
    if isinstance(o, list): return [trim(x, n) for x in o[:n]] + ([f"...{len(o) - n} more"] if len(o) > n else [])
    if isinstance(o, dict): return {k: trim(v, n) for k, v in o.items()}
    return o

def cited_ids(s):
    f = s.findings or {}
    ids = {e for i in f.get("insights", []) for e in i.get("evidence_ids", [])}
    ids |= {k.get("evidence_id") for k in f.get("kpis", []) if k.get("evidence_id")}
    ids |= {c["evidence_id"] for c in s.charts}
    return ids

def brief(s):
    """Compact fact sheet used by the critic and the narrator."""
    f = s.findings or {}
    ev = {k: {"tool": s.evidence[k]["tool"], "args": s.evidence[k]["args"], "result": trim(s.evidence[k]["result"])}
          for k in sorted(cited_ids(s)) if k in s.evidence}
    issues = next((e["result"].get("issues") for e in reversed(list(s.evidence.values())) if e["tool"] == "detect_issues"), [])
    return {"goal": s.goal, "dataset": {"file": s.filename, "rows_original": len(s.original), "rows_now": len(s.work),
                                         "columns": list(map(str, s.work.columns))},
            "data_quality_issues_found": issues,
            "cleaning_audit": [{k: v for k, v in a.items() if k != "ts"} for a in s.audit],
            "pending_not_applied": list(s.pending.values()),
            "summary": f.get("summary"), "kpis": f.get("kpis"), "insights": f.get("insights"),
            "recommendations": f.get("recommendations"), "caveats": f.get("caveats", []), "evidence": ev}