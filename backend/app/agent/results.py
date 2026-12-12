"""The single source of truth for what an analysis found.

Dashboard, PDF report, saved history and Ask-your-data context ALL read ``build_snapshot``. Nothing downstream recomputes a metric:
KPIs, insights, charts and recommendations are the verified findings stored in the session; the data-quality block is computed
here, once, from the original and the current dataframe. This is what keeps the same number identical on every surface.
"""
import pandas as pd

from . import tools as T
from .state import quality_snapshot

CONF_LABEL = {"high": "High confidence", "limited": "Important, with limitations", "exploratory": "Exploratory observation"}


def quality_block(s):
    """Before/after data quality, computed from real data (never hard-coded): rows, duplicates, missing values per column."""
    before, after = s.quality_before or quality_snapshot(s.original), quality_snapshot(s.work)
    items = [{"key": "rows", "column": None, "before": before["rows"], "after": after["rows"]},
             {"key": "duplicates", "column": None, "before": before["duplicates"], "after": after["duplicates"]}]
    cols = list(dict.fromkeys(list(before["missing_by_column"]) + list(after["missing_by_column"])))
    for c in cols:
        items.append({"key": "missing", "column": c, "before": before["missing_by_column"].get(c, 0), "after": after["missing_by_column"].get(c, 0)})
    issues = T.scan_issues(s.work)
    flagged = [{"type": i["type"], "column": i.get("column"), "count": i["count"]} for i in issues if i["type"] in ("extreme_outliers", "outliers_iqr", "negative_values")]
    applied = [a for a in s.audit if a.get("decision") != "rejected" and "rows_after" in a]
    rejected = [a for a in s.audit if a.get("decision") == "rejected"]
    clean = all(i["after"] == 0 for i in items if i["key"] in ("duplicates", "missing"))
    return {"items": items, "flagged_not_changed": flagged, "changes_applied": len(applied), "changes_rejected": len(rejected),
            "columns": after["columns"], "all_clear": clean and not flagged}


def build_snapshot(s):
    """Everything a surface needs to render an analysis, from one verified source."""
    v = s.view(); f = v["findings"] or {}
    insights = f.get("insights", [])
    return {
        "session_id": s.id, "filename": s.filename, "status": s.status, "stale": v["stale"],
        "mode": f.get("mode", "ai"), "lang": f.get("lang"), "summary": f.get("summary", ""),
        "kpis": f.get("kpis", []), "charts": v["charts"], "insights": insights,
        "insights_by_confidence": {k: [i for i in insights if i.get("confidence", "high") == k] for k in ("high", "limited", "exploratory")},
        "recommendations": f.get("recommendations", []), "caveats": f.get("caveats", []), "review": f.get("review"),
        "coverage": f.get("coverage", {}), "facts": f.get("facts", {}), "provenance": f.get("provenance"),
        "restore_unverified": bool(s.metrics.get("rehydrate_unverified")),
        "quality": quality_block(s), "audit": s.audit, "pending": list(s.pending.values()),
        "rows_original": len(s.original), "rows_now": len(s.work),
        "rejected_claims": s.metrics.get("rejected_claims", [])[-8:],
        "fallback_reason": s.metrics.get("fallback_reason") if s.metrics.get("offline") and not s.metrics.get("offline_forced") else None,
        "offline_forced": bool(s.metrics.get("offline_forced")),
    }
