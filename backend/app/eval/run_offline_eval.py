"""Deterministic T1-T5 evaluation for Basrar's no-LLM analysis path.

Run from backend/: PYTHONPATH=. python -m app.eval.run_offline_eval
This script approves queued operations only inside the synthetic evaluation sessions.
"""
import json
from pathlib import Path

import pandas as pd

from app.agent.state import new_session
from app.agent.offline import run_offline, resume_offline
from app.agent.tools import SENSITIVE_OPS

DATA = Path(__file__).parent / "data"


def run_one(path: Path):
    trap = path.stem.split("_")[0]
    frame = pd.read_csv(path)
    truth_path = path.with_suffix(".json")
    truth = json.loads(truth_path.read_text(encoding="utf-8")) if truth_path.exists() else {}
    session = new_session(frame, path.name)
    original = session.original.copy()
    result = run_offline(session, "Evaluate business performance, data quality, trends and anomalies.", "EN")

    for _ in range(5):
        if result.get("status") != "needs_approval":
            break
        decisions = {item["id"]: True for item in result.get("pending", [])}
        result = resume_offline(session, decisions)

    findings = session.findings or {}
    insights = [item.get("text", "") for item in findings.get("insights", [])]
    insights_text = "\n".join(insights).lower()
    caveats_text = "\n".join(findings.get("caveats", [])).lower()
    checks = {
        "analysis_completed": result.get("status") == "done",
        "original_file_unchanged": session.original.equals(original),
        "sensitive_changes_user_approved": all(
            item.get("approved_by", "").startswith("user")
            for item in session.audit
            if item.get("op") in SENSITIVE_OPS and item.get("decision") != "rejected"
        ),
    }

    if trap == "t1":
        checks["duplicate_rows_removed_after_approval"] = len(session.work) == len(frame) - truth.get("duplicates", -1)
        checks["negative_profit_preserved"] = int((session.work["Profit"] < 0).sum()) == truth.get("negative_profit_unique_rows", -1)
        checks["discount_association_not_causation"] = "higher average discount" in insights_text and "not proof of causation" in insights_text
    elif trap == "t2":
        checks["sales_converted_to_numeric"] = pd.api.types.is_numeric_dtype(session.work["Sales"])
        checks["all_order_dates_parsed"] = pd.api.types.is_datetime64_any_dtype(session.work["Order Date"]) and session.work["Order Date"].notna().all()
    elif trap == "t3":
        checks["high_missing_column_not_imputed"] = not any(
            item.get("op") == "impute" and item.get("params", {}).get("column") == "Discount_Code"
            for item in session.audit
        )
        checks["missingness_disclosed"] = "discount_code still has" in insights_text
    elif trap == "t4":
        checks["observed_november_peak_reported"] = "2024-11" in insights_text
        checks["forecast_backtest_reported"] = "forecast backtest error" in insights_text
    elif trap == "t5":
        checks["three_extreme_sales_records_identified"] = "3 extreme sales observations" in insights_text
        checks["leading_segment_flagged_for_validation"] = "ranking as stable" in insights_text
        checks["extreme_values_not_capped"] = not any(item.get("op") == "cap_outliers" for item in session.audit)
        checks["low_forecast_reliability_disclosed"] = "low reliability" in caveats_text

    checks = {name: bool(value) for name, value in checks.items()}
    return {
        "trap": path.stem,
        "status": result.get("status"),
        "checks": checks,
        "passed": sum(bool(value) for value in checks.values()),
        "total": len(checks),
        "kpis": len(findings.get("kpis", [])),
        "insights": len(findings.get("insights", [])),
        "charts": len(session.charts),
        "audit_entries": len(session.audit),
        "pending": len(session.pending),
    }


def main():
    results = [run_one(path) for path in sorted(DATA.glob("t[1-5]_*.csv"))]
    for result in results:
        print(f"\n{result['trap']}: {result['passed']}/{result['total']} checks | "
              f"{result['kpis']} KPIs | {result['insights']} insights | {result['charts']} charts")
        for name, passed in result["checks"].items():
            print(f"  {'PASS' if passed else 'FAIL'}  {name}")
    total = sum(item["total"] for item in results)
    passed = sum(item["passed"] for item in results)
    print(f"\nOFFLINE EVALUATION: {passed}/{total} checks passed")
    (DATA / "offline_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
