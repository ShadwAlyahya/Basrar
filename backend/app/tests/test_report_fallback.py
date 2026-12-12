import pandas as pd

try:
    from app.agent.state import new_session
    from app.agent.router import _fallback_report
except ModuleNotFoundError:
    from agent.state import new_session
    from agent.router import _fallback_report


def test_offline_report_uses_applied_audit_and_arabic_language():
    session = new_session(pd.DataFrame({"Sales": [10, 20], "Region": ["East", "West"]}), "sample.csv")
    session.findings = {
        "mode": "offline",
        "summary": "Rule-based analysis of 2 records and 2 columns.",
        "kpis": [{"title": "Total Sales", "value": "30.00"}],
        "insights": [{"text": "East leads Sales with 20."}],
        "recommendations": [{"title": "Review the leading segment", "reasoning": "Investigate the segment."}],
        "caveats": ["Forecast not available."],
    }
    session.audit = [{
        "op": "drop_duplicates", "params": {}, "rows_before": 3,
        "rows_after": 2, "affected": 1, "approved_by": "user",
    }]
    session.metrics["offline_notes"] = ["A column was left unchanged."]

    report = _fallback_report(session, "AR")

    assert report["lang"] == "AR"
    assert "3 → 2 صف" in report["data_cleaning"]
    assert "30.00" in report["eda_analysis"]
    assert "Forecast not available." in report["limitations"]
    assert "دون استخدام نموذج ذكاء اصطناعي" in report["warnings"][0]


def test_offline_report_does_not_claim_rejected_operations_were_applied():
    session = new_session(pd.DataFrame({"Sales": [10, 20], "Region": ["East", "West"]}), "sample.csv")
    session.findings = {"mode": "offline", "summary": "Done", "kpis": [], "insights": [], "recommendations": [], "caveats": []}
    session.audit = [{
        "op": "drop_duplicates", "params": {}, "rows_before": 3,
        "rows_after": 2, "affected": 1, "approved_by": "user", "decision": "rejected",
    }]

    report = _fallback_report(session, "EN")

    assert "No data changes were applied." in report["data_cleaning"]
    assert "Remove duplicate rows" not in report["data_cleaning"]


def test_extreme_outlier_detection_flags_only_robust_extremes_in_t5():
    from pathlib import Path
    try:
        from app.agent.tools import detect_issues, inspect_rows
    except ModuleNotFoundError:
        from agent.tools import detect_issues, inspect_rows

    data_path = Path(__file__).parents[1] / "eval" / "data" / "t5_outlier_typos.csv"
    frame = pd.read_csv(data_path)
    session = new_session(frame, data_path.name)
    detected = detect_issues(session)
    sales_issue = next(i for i in detected["issues"] if i.get("type") == "extreme_outliers" and i.get("column") == "Sales")
    inspected = inspect_rows(session, "extreme_outlier", column="Sales")

    assert sales_issue["count"] == 3
    assert inspected["count"] == 3
    assert inspected["flagged_value_range"]["max"] == 448720.0


def test_correlations_exclude_identifier_columns():
    try:
        from app.agent.tools import correlations
    except ModuleNotFoundError:
        from agent.tools import correlations

    frame = pd.DataFrame({
        "row_id": list(range(1, 31)),
        "Revenue": [x * 10 for x in range(1, 31)],
        "Profit": [x * 3 + (x % 2) for x in range(1, 31)],
    })
    session = new_session(frame, "correlation.csv")
    result = correlations(session)

    assert "row_id" in result["excluded_identifier_columns"]
    assert all("row_id" not in (pair["a"], pair["b"]) for pair in result["pairs"])


def test_offline_t5_reports_extreme_values_without_mutating_them():
    from pathlib import Path
    try:
        from app.agent.offline import run_offline
    except ModuleNotFoundError:
        from agent.offline import run_offline

    data_path = Path(__file__).parents[1] / "eval" / "data" / "t5_outlier_typos.csv"
    frame = pd.read_csv(data_path)
    session = new_session(frame, data_path.name)
    result = run_offline(session, "Check sales anomalies and leading regions", "EN")

    assert result["status"] == "done"
    assert session.original.equals(frame)
    assert any("3 extreme Sales observations" in x["text"] for x in session.findings["insights"])
    assert any("ranking as stable" in x["text"] for x in session.findings["insights"])
    assert any("Forecast" in x and "low reliability" in x for x in session.findings["caveats"])


def test_offline_t3_does_not_impute_high_missingness_column():
    from pathlib import Path
    try:
        from app.agent.offline import run_offline
    except ModuleNotFoundError:
        from agent.offline import run_offline

    data_path = Path(__file__).parents[1] / "eval" / "data" / "t3_high_missing.csv"
    frame = pd.read_csv(data_path)
    session = new_session(frame, data_path.name)
    result = run_offline(session, "Review category performance", "EN")
    if result["status"] == "needs_approval":
        from app.agent.offline import resume_offline
        result = resume_offline(session, {p["id"]: True for p in result["pending"]})

    assert result["status"] == "done"
    assert not any(a.get("op") == "impute" and a.get("params", {}).get("column") == "Discount_Code" for a in session.audit)
    assert any("Discount_Code still has" in x["text"] for x in session.findings["insights"])


def test_offline_report_route_never_calls_narrator(monkeypatch):
    try:
        from app.agent import router as router_module
    except ModuleNotFoundError:
        from agent import router as router_module

    session = new_session(pd.DataFrame({"Sales": [10, 20], "Region": ["East", "West"]}), "sample.csv")
    session.metrics["offline"] = True
    session.findings = {"mode": "offline", "summary": "Offline complete", "kpis": [], "insights": [], "recommendations": [], "caveats": []}
    monkeypatch.setitem(router_module.SESSIONS, session.id, session)
    monkeypatch.setattr(router_module.narrator, "build_report", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("LLM narrator must not run")))

    result = router_module.report(session.id, "EN")

    assert result["lang"] == "EN"
    assert "without an AI model" in result["limitations"]


def test_offline_t1_preserves_real_negative_profit_and_reports_discount_association():
    from pathlib import Path
    try:
        from app.agent.offline import run_offline, resume_offline
    except ModuleNotFoundError:
        from agent.offline import run_offline, resume_offline

    data_path = Path(__file__).parents[1] / "eval" / "data" / "t1_dupes_negative_profit.csv"
    frame = pd.read_csv(data_path)
    session = new_session(frame, data_path.name)
    result = run_offline(session, "Investigate unprofitable orders", "EN")
    if result["status"] == "needs_approval":
        result = resume_offline(session, {p["id"]: True for p in result["pending"]})

    assert result["status"] == "done"
    assert int((session.work["Profit"] < 0).sum()) == 343
    assert any("higher average Discount" in x["text"] and "not proof of causation" in x["text"] for x in session.findings["insights"])


def test_offline_t4_reports_observed_november_peak():
    from pathlib import Path
    try:
        from app.agent.offline import run_offline
    except ModuleNotFoundError:
        from agent.offline import run_offline

    data_path = Path(__file__).parents[1] / "eval" / "data" / "t4_seasonal_peak.csv"
    frame = pd.read_csv(data_path)
    session = new_session(frame, data_path.name)
    result = run_offline(session, "Analyze seasonality and forecast", "EN")

    assert result["status"] == "done"
    assert any("2024-11" in x["text"] for x in session.findings["insights"])
