"""Deterministic analysis tools. Every analytic result is stored as Evidence (E1, E2, ...).
Process rules are enforced HERE (in code), not only in the prompt."""
import json, os, re, uuid, warnings
import numpy as np, pandas as pd
from .state import Session, log
from .guard import numbers_in, supported, unverified, unverified_pairs, evidence_pool, fact_pool, find_derivation, _CALC_OPS, _AR

warnings.filterwarnings("ignore")
SAFE_OPS = {"strip_whitespace", "parse_dates", "cast_numeric"}                       # auto-applied + logged
SENSITIVE_OPS = {"drop_duplicates", "impute", "drop_missing_rows", "cap_outliers"}   # need user approval
ANALYTIC = {"aggregate", "correlations", "distribution", "forecast", "what_if", "kpi", "calc", "compare_periods", "ratio_by_group", "seasonality"}
REQUIRED = {"parse_dates": ["column"], "cast_numeric": ["column"], "drop_missing_rows": ["column"],
            "impute": ["column"], "cap_outliers": ["column"]}
REDACT = os.getenv("REDACT_SAMPLES") == "1"      # set to 1 to never send raw cell values to the LLM

def _j(o):
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, (float, np.floating)): return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, (pd.Timestamp, pd.Period)): return str(o)
    if isinstance(o, dict): return {str(k): _j(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_j(x) for x in o]
    return o

def _ev(s: Session, tool, args, result):
    eid = f"E{len(s.evidence) + 1}"
    s.evidence[eid] = {"tool": tool, "args": _j(args), "result": _j(result), "data_version": s.data_version}
    return {"evidence_id": eid, **_j(result)}

def _col(s, c):
    if c not in s.work.columns:
        raise ValueError(f"Unknown column '{c}'. Available: {list(map(str, s.work.columns))}")
    return s.work[c]

# ------------------------------------------------------------------ understanding
def _looks_like_dates(xs):
    try: return _parse_dates_robust(pd.Series(list(xs), dtype="string"))[0].notna().mean() > .8
    except Exception: return False

def profile_dataset(s, **_):
    df = s.work; cols = []
    for c in df.columns:
        x = df[c]
        if pd.api.types.is_numeric_dtype(x): kind = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(x): kind = "datetime"
        else:
            kind = "text/categorical"; xs = x.dropna().astype(str).head(200)
            if len(xs):
                if pd.to_numeric(xs.str.replace(r"[,$%\s]", "", regex=True), errors="coerce").notna().mean() > .9: kind = "numeric_stored_as_text"
                elif _looks_like_dates(xs): kind = "date_stored_as_text"
                elif x.nunique() == len(x.dropna()) and len(x) > 20: kind = "identifier"
        cols.append({"name": str(c), "dtype": str(x.dtype), "semantic": kind, "missing": int(x.isna().sum()),
                     "missing_pct": round(x.isna().mean() * 100, 2), "unique": int(x.nunique()),
                     "sample": [] if REDACT else x.dropna().head(3).astype(str).tolist()})
    return _ev(s, "profile_dataset", {}, {"rows": len(df), "columns": len(df.columns), "schema": cols})

def detect_issues(s, **_):
    issues = scan_issues(s.work)
    return _ev(s, "detect_issues", {}, {"rows": len(s.work), "issues": issues})

def scan_issues(df):
    """Pure data-quality scan (no evidence side effects): used by detect_issues and by read-only views such as the dashboard."""
    issues = []
    d = int(df.duplicated().sum())
    if d: issues.append({"type": "duplicates", "count": d, "pct": round(d / len(df) * 100, 2)})
    for c in df.columns:
        m = int(df[c].isna().sum())
        if m: issues.append({"type": "missing", "column": str(c), "count": m, "pct": round(m / len(df) * 100, 2)})
    for c in df.select_dtypes("number").columns:
        x = df[c].dropna()
        if x.empty: continue
        q1, q3 = x.quantile([.25, .75]); iqr = q3 - q1
        o = int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()) if iqr else 0
        if o: issues.append({"type": "outliers_iqr", "column": str(c), "count": o, "max": float(x.max()), "median": float(x.median())})
        median = float(x.median())
        mad = float((x - median).abs().median())
        if mad > 0:
            robust_z = 0.6745 * (x - median) / mad
            extreme = int((robust_z.abs() > 10).sum())
            if extreme:
                issues.append({"type": "extreme_outliers", "column": str(c), "count": extreme,
                               "threshold_robust_z": 10, "max_abs_robust_z": float(robust_z.abs().max())})
        n = int((x < 0).sum())
        if n: issues.append({"type": "negative_values", "column": str(c), "count": n})
    for c in _text_cols(df):
        x = df[c].dropna().astype(str)
        if not len(x): continue
        if pd.to_numeric(x.str.replace(r"[,$%\s]", "", regex=True), errors="coerce").notna().mean() > .9:
            issues.append({"type": "numeric_stored_as_text", "column": str(c)})
        elif _looks_like_dates(x.head(200)):
            issues.append({"type": "date_stored_as_text", "column": str(c)})
        if (x != x.str.strip()).any(): issues.append({"type": "whitespace", "column": str(c)})
    return issues

def inspect_rows(s, condition, column=None, limit=8, **_):
    df = s.work
    if condition == "duplicate": mask = df.duplicated(keep=False)
    else:
        if not column: raise ValueError("column is required for this condition")
        x = _col(s, column)
        if condition == "missing": mask = x.isna()
        elif condition == "negative": mask = x < 0
        elif condition == "outlier":
            q1, q3 = x.quantile([.25, .75]); iqr = q3 - q1; mask = (x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)
        elif condition == "extreme_outlier":
            if not pd.api.types.is_numeric_dtype(x): raise ValueError("extreme_outlier requires a numeric column")
            values = x.dropna(); median = values.median(); mad = (values - median).abs().median()
            mask = pd.Series(False, index=x.index) if not mad or pd.isna(mad) else (0.6745 * (x - median) / mad).abs() > 10
        else: raise ValueError("condition must be missing|negative|duplicate|outlier|extreme_outlier")
    sub, rest = df[mask], df[~mask]; num = list(df.select_dtypes("number").columns)[:6]
    res = {"count": int(mask.sum()), "pct_of_rows": round(mask.mean() * 100, 2),
           "sample": [] if REDACT else sub.head(int(limit)).astype(str).to_dict("records"),
           "numeric_means_flagged_vs_rest": {str(c): {"flagged": sub[c].mean(), "rest": rest[c].mean()} for c in num}}
    if column and condition in ("outlier", "extreme_outlier", "negative") and pd.api.types.is_numeric_dtype(df[column]):
        res["flagged_sum"] = float(sub[column].sum()); res["column_total"] = float(df[column].sum())
        res["flagged_value_range"] = {"min": sub[column].min(), "max": sub[column].max(), "median": sub[column].median(),
                                      "rest_median": rest[column].median()}
        if condition == "extreme_outlier":
            res["robust_z_threshold"] = 10
            rv = rest[column].dropna()
            if len(rv):
                q1, q3 = rv.quantile([.25, .75]); lo, hi = float(q1), float(q3); med = float(rv.median()); fits = 0
                for v in sub[column].dropna():
                    if v > 0 and any(lo <= v / 10 ** k <= hi for k in (1, 2, 3, 4)): fits += 1
                res["flagged_vs_typical_ratio"] = {"min": round(float(sub[column].min() / med), 2) if med else None, "max": round(float(sub[column].max() / med), 2) if med else None}
                res["fits_typical_range_if_scaled_down"] = int(fits)     # an extra-zero / decimal-shift entry error would land back in the normal range
                res["likely_entry_error"] = bool(len(sub) and fits >= max(1, int(np.ceil(len(sub) * 0.5))))
        res["share_of_column_total_pct"] = round(float(sub[column].sum() / df[column].sum() * 100), 2) if df[column].sum() else None
    return _ev(s, "inspect_rows", {"column": column, "condition": condition}, res)

# ------------------------------------------------------------------ cleaning
_NUMDATE = r"^(\d{1,2})([/.\-])(\d{1,2})\2(\d{4})$"
_ISODATE = r"^(\d{4})([/.\-])(\d{1,2})\2(\d{1,2})$"

def _is_identifier_column(df, column):
    """Exclude identifier-like fields from metric selection and correlation scans."""
    name = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(column)).lower()
    tokens = {x for x in re.split(r"[^a-z0-9]+", name) if x}
    id_tokens = {"id", "identifier", "index", "row", "serial", "uuid", "guid", "zipcode", "postal", "phone"}
    if tokens & id_tokens or name.endswith(("_id", "id_number")):
        return True
    x = df[column].dropna()
    if len(x) >= 30 and x.nunique() / len(x) >= 0.995:
        business_tokens = {"sales", "revenue", "amount", "profit", "income", "price", "cost", "quantity", "qty", "discount", "score", "rating", "age", "weight", "duration", "temperature",
                           "marketing", "spend", "expense", "expenses", "budget", "margin", "total", "value", "units", "volume", "salary", "balance"}
        # Identifiers are whole numbers or codes. A column of decimal measurements (2.37, 118.4 ...) is almost always unique by nature
        # (spend, price, weight) and is NOT an identifier, so it must not be dropped from the analysis.
        integer_valued = pd.api.types.is_numeric_dtype(x) and bool((x == x.round()).all())
        if integer_valued and not (tokens & business_tokens):
            return True
    return False


def _text_cols(df):
    return [c for c in df.columns if pd.api.types.is_object_dtype(df[c]) or pd.api.types.is_string_dtype(df[c])]

def _free_dates(vals):
    try: return pd.to_datetime(vals, format="mixed", errors="coerce")
    except (TypeError, ValueError): return vals.map(lambda v: pd.to_datetime(v, errors="coerce"))

def _parse_dates_robust(series, dayfirst=None):
    """Mixed formats. For numeric dd?sep?dd?sep?yyyy patterns the day/month order is INFERRED per separator from unambiguous
    values (a field > 12), instead of trusting one global format. Returns (parsed, info)."""
    s = series.astype("string").str.strip(); out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    info = {"date_conventions": {}, "ambiguous_resolved": 0, "ambiguous_guessed": 0}
    iso = s.str.extract(_ISODATE); isom = iso[0].notna()
    if isom.any():
        out.loc[isom] = pd.to_datetime(pd.DataFrame({"year": iso.loc[isom, 0].astype(int), "month": iso.loc[isom, 2].astype(int), "day": iso.loc[isom, 3].astype(int)}), errors="coerce").values
    num = s.str.extract(_NUMDATE); numm = num[0].notna() & ~isom
    for sep in sorted(set(num.loc[numm, 1])):
        idx = numm & (num[1] == sep); a, b, y = num.loc[idx, 0].astype(int), num.loc[idx, 2].astype(int), num.loc[idx, 3].astype(int)
        first, second = int((a > 12).sum()), int((b > 12).sum())
        order = "DMY" if (first and not second) else "MDY" if (second and not first) else ("DMY" if dayfirst else "MDY")
        ambiguous = int(((a <= 12) & (b <= 12) & (a != b)).sum())
        if first and second:            # mixed inside one pattern: decide per value, default order for the undecidable ones
            day = np.where(a > 12, a, np.where(b > 12, b, a if order == "DMY" else b)); month = np.where(a > 12, b, np.where(b > 12, a, b if order == "DMY" else a))
        else:
            day, month = (a, b) if order == "DMY" else (b, a)
        out.loc[idx] = pd.to_datetime(pd.DataFrame({"year": y.values, "month": np.asarray(month), "day": np.asarray(day)}, index=a.index), errors="coerce").values
        evidence = bool(first or second)
        info["date_conventions"][sep] = order + ("" if evidence else " (default, no evidence)")
        info["ambiguous_resolved" if evidence else "ambiguous_guessed"] += ambiguous
    rest = s.notna() & ~isom & ~numm
    if rest.any(): out.loc[rest] = _free_dates(s[rest]).values
    return out, info

def _apply(df, op, p):
    df = df.copy(); affected = 0; extra = {}
    if op == "strip_whitespace":
        per = {}
        for c in _text_cols(df):
            m = df[c].map(lambda v: isinstance(v, str) and v != v.strip())
            if m.any(): df.loc[m, c] = df.loc[m, c].map(str.strip); per[str(c)] = int(m.sum())
        affected = sum(per.values()); extra["cells_changed_by_column"] = per
    elif op == "parse_dates":
        c = p["column"]; na0 = int(df[c].isna().sum())
        if pd.api.types.is_datetime64_any_dtype(df[c]): extra["failed_to_parse"] = 0
        else:
            parsed, info = _parse_dates_robust(df[c], p.get("dayfirst")); df[c] = parsed; extra.update(info)
            extra["failed_to_parse"] = int(parsed.isna().sum()) - na0
        affected = int(df[c].notna().sum())
    elif op == "cast_numeric":
        c = p["column"]; na0 = int(df[c].isna().sum())
        t = df[c].astype(str).str.replace(r"^\((.*)\)$", r"-\1", regex=True).str.replace(r"[,$%\s]", "", regex=True)
        df[c] = pd.to_numeric(t, errors="coerce")
        affected = int(df[c].notna().sum()); extra["failed_to_parse"] = int(df[c].isna().sum()) - na0
    elif op == "drop_duplicates":
        n = len(df); df = df.drop_duplicates(subset=p.get("subset") or None); affected = n - len(df)
    elif op == "drop_missing_rows":
        n = len(df); df = df.dropna(subset=[p["column"]]); affected = n - len(df)
    elif op == "impute":
        c, m = p["column"], p.get("method", "median"); affected = int(df[c].isna().sum())
        if m == "constant":
            v = p.get("value"); v = float(v) if pd.api.types.is_numeric_dtype(df[c]) else v
        elif m == "mean": v = df[c].mean()
        elif m == "mode": v = df[c].mode().iloc[0]
        else: v = df[c].median()
        df[c] = df[c].fillna(v); extra["fill_value"] = _j(v)
    elif op == "cap_outliers":
        c = p["column"]; q1, q3 = df[c].quantile([.25, .75]); iqr = q3 - q1; lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        affected = int(((df[c] < lo) | (df[c] > hi)).sum()); df[c] = df[c].clip(lo, hi); extra["bounds"] = [_j(lo), _j(hi)]
    else: raise ValueError(f"unknown operation {op}")
    return df, affected, extra

def _preview(s, op, p):
    new, affected, extra = _apply(s.work, op, p); drift = {}
    for c in s.work.select_dtypes("number").columns:
        a, b = float(s.work[c].sum()), float(new[c].sum()) if c in new.columns else 0.0
        if a and abs((b - a) / abs(a)) > 1e-4: drift[str(c)] = round((b - a) / abs(a) * 100, 2)
    return _j({"rows_before": len(s.work), "rows_after": len(new), "affected": affected,
               "column_sum_drift_pct": drift, **extra})

def _invalidate(s):
    s.data_version += 1; s.dirty = True; s.charts = []; s.findings = {}

def _execute(s, op, p, approved_by):
    before = len(s.work)
    new, affected, extra = _apply(s.work, op, p)
    s.work = new; _invalidate(s)
    log(s, op=op, params=p, rows_before=before, rows_after=len(new), affected=affected, approved_by=approved_by,
        data_version=s.data_version, **extra)
    return _j({"rows_before": before, "rows_after": len(new), "affected": affected, **extra,
               "note": "Data changed: earlier analytic results and charts are invalidated; recompute what you need."})

def propose_cleaning(s, operation, params=None, reason="", force_approval=False, **_):
    p = params or {}
    if operation not in SAFE_OPS | SENSITIVE_OPS: raise ValueError(f"unknown operation {operation}")
    for k in REQUIRED.get(operation, []):
        if k not in p: raise ValueError(f"params.{k} is required for {operation}")
    if "column" in p: _col(s, p["column"])
    if operation == "impute":
        mp = float(_col(s, p["column"]).isna().mean() * 100)
        if mp > 60: raise ValueError(f"Refused: {p['column']} is {mp:.0f}% missing; imputing would fabricate most values. "
                                     "Exclude the column from analysis and state this as a limitation.")
    if operation in SAFE_OPS and not force_approval:
        if operation in ("parse_dates", "cast_numeric"):
            _, _, ex = _apply(s.work, operation, p); nonnull = int(s.work[p["column"]].notna().sum()); bad = ex.get("failed_to_parse", 0)
            if nonnull and bad > 0.02 * nonnull:
                raise ValueError(f"Refused: converting {p['column']} would turn {bad} of {nonnull} values ({bad / nonnull * 100:.0f}%) into missing. "
                                 "Not applied, so no data is lost. Review the column's formats before converting.")
        return {"status": "applied_automatically", **_execute(s, operation, p, "auto(safe)")}
    for a in s.pending.values():
        if a["operation"] == operation and a["params"] == p: return {"status": "already_pending", "approval_id": a["id"]}
    pid = "A" + uuid.uuid4().hex[:5]
    prev = _preview(s, operation, p)
    s.pending[pid] = {"id": pid, "operation": operation, "params": p, "reason": reason, "preview": prev}
    return {"status": "awaiting_user_approval", "approval_id": pid, "preview": prev,
            "note": "NOT executed. Do not assume it happened. Finish your turn by explaining to the user what you found and recommend."}

def apply_decisions(s, decisions: dict):
    """decision: True = approve, False = reject, dict = approve with parameter overrides (user edited it)."""
    out = []
    for pid, dec in decisions.items():
        a = s.pending.pop(pid, None)
        if not a: continue
        if dec is False or dec is None:
            log(s, op=a["operation"], params=a["params"], decision="rejected", approved_by="user"); out.append({**a, "decision": "rejected"}); continue
        params = {**a["params"], **dec} if isinstance(dec, dict) else a["params"]
        try:
            out.append({"id": pid, "operation": a["operation"], "params": params, "decision": "approved",
                        **_execute(s, a["operation"], params, "user(modified)" if isinstance(dec, dict) else "user")})
        except Exception as e:
            out.append({"id": pid, "operation": a["operation"], "decision": "failed", "error": str(e)})
    return out

def verify_cleaning(s, **_):
    checks = []
    for c, base in s.baseline.items():
        if c in s.work.columns and pd.api.types.is_numeric_dtype(s.work[c]):
            now = float(s.work[c].sum()); drift = (now - base) / abs(base) * 100 if base else 0
            checks.append({"column": c, "sum_before": base, "sum_after": now, "drift_pct": round(drift, 2), "flag": abs(drift) > 1})
    expected_removed = sum(a["rows_before"] - a["rows_after"] for a in s.audit if "rows_after" in a)
    actual_removed = len(s.original) - len(s.work)
    s.dirty = False
    return _ev(s, "verify_cleaning", {}, {"rows_original": len(s.original), "rows_now": len(s.work), "rows_removed": len(s.original) - len(s.work),
               "row_accounting_consistent": expected_removed == actual_removed,
               "totals": checks, "columns_with_drift": [x["column"] for x in checks if x["flag"]],
               "audit_ops_applied": [a["op"] for a in s.audit if a.get("decision") != "rejected"],
               "tip": "Drift is acceptable only if explained by an approved operation in the audit log; mention it in the findings."})

# ------------------------------------------------------------------ analysis
def kpi(s, metric=None, agg="sum", **_):
    df = s.work
    if agg == "count" or not metric: return _ev(s, "kpi", {"metric": metric, "agg": "count"}, {"value": len(df), "metric": "rows"})
    x = _col(s, metric)
    return _ev(s, "kpi", {"metric": metric, "agg": agg}, {"metric": metric, "agg": agg, "value": x.agg(agg), "non_null": int(x.notna().sum())})

def aggregate(s, group_by, metric=None, agg="sum", top_n=10, freq=None, **_):
    df = s.work; g = _col(s, group_by)
    if freq: g = pd.to_datetime(g, errors="coerce").dt.to_period(freq)
    r = df.groupby(g).size() if (agg == "count" or not metric) else df.groupby(g)[_col(s, metric).name].agg(agg)
    total_groups = len(r)
    r = r.sort_index() if freq else r.sort_values(ascending=False).head(int(top_n))
    return _ev(s, "aggregate", {"group_by": group_by, "metric": metric, "agg": agg, "freq": freq, "top_n": top_n},
               {"rows": [{"name": str(k), "value": v} for k, v in r.items()], "groups_total": total_groups,
                "total_shown": float(r.sum()), "note": "top_n subset" if (not freq and total_groups > len(r)) else None})

def correlations(s, min_abs=0.3, **_):
    numeric = s.work.select_dtypes("number")
    excluded = [str(c) for c in numeric.columns if _is_identifier_column(s.work, c)]
    usable = [c for c in numeric.columns if c not in excluded and numeric[c].nunique(dropna=True) > 2]
    n = numeric[usable].iloc[:, :15]
    if n.shape[1] < 2:
        return _ev(s, "correlations", {"min_abs": min_abs}, {
            "pairs": [], "excluded_identifier_columns": excluded,
            "note": "fewer than 2 usable non-identifier numeric columns"})
    m = n.corr(method="pearson", min_periods=3)
    pairs = [{"a": str(a), "b": str(b), "r": float(m.loc[a, b])}
             for i, a in enumerate(m.columns) for b in m.columns[i + 1:]
             if pd.notna(m.loc[a, b]) and abs(m.loc[a, b]) >= min_abs]
    return _ev(s, "correlations", {"min_abs": min_abs}, {
        "pairs": sorted(pairs, key=lambda x: -abs(x["r"]))[:10],
        "n_rows": len(n), "columns_analyzed": list(map(str, n.columns)),
        "excluded_identifier_columns": excluded,
        "note": "Pearson; pairwise complete observations; correlation is not causation"})

def _edge(v, span):
    """Readable bin edge: compact (1.2K, 3.4M) for big ranges, enough decimals for small ones (0.05, 0.1)."""
    a = abs(v)
    if a >= 1e9: return f"{v / 1e9:.1f}B"
    if a >= 1e6: return f"{v / 1e6:.1f}M"
    if a >= 1e4: return f"{v / 1e3:.0f}K"
    if a >= 1e3: return f"{v / 1e3:.1f}K"
    dec = 0 if span >= 20 else 1 if span >= 2 else 2 if span >= 0.2 else 3
    return f"{v:.{dec}f}"

def distribution(s, column, **_):
    x = _col(s, column)
    if pd.api.types.is_numeric_dtype(x):
        vals = x.dropna()
        if vals.empty: raise ValueError(f"{column} has no values")
        h, e = np.histogram(vals, bins=min(10, max(1, int(vals.nunique()))))
        span = float(e[-1] - e[0])
        return _ev(s, "distribution", {"column": column}, {"stats": x.describe().to_dict(), "skew": x.skew(), "column": str(column),
                   "rows": [{"name": f"{_edge(e[i], span)} to {_edge(e[i + 1], span)}", "value": int(h[i]), "bin_start": float(e[i]), "bin_end": float(e[i + 1])} for i in range(len(h))]})
    vc = x.value_counts().head(10)
    return _ev(s, "distribution", {"column": column}, {"rows": [{"name": str(k), "value": int(v)} for k, v in vc.items()]})

def forecast(s, date_col, metric, periods=6, freq="M", **_):
    d = s.work.assign(_d=pd.to_datetime(_col(s, date_col), errors="coerce")).dropna(subset=["_d"])
    y = d.groupby(d["_d"].dt.to_period(freq))[_col(s, metric).name].sum().sort_index()
    if len(y) < 8: raise ValueError(f"Only {len(y)} periods - too few for a reliable forecast")
    full = pd.period_range(y.index.min(), y.index.max(), freq=freq); gaps = len(full) - len(y); y = y.reindex(full, fill_value=0)
    def fit(series, h):
        try:
            from statsmodels.tsa.holtwinters import ExponentialSmoothing
            sp = 12 if freq == "M" and len(series) >= 24 else None
            return np.asarray(ExponentialSmoothing(series.values, trend="add", seasonal="add" if sp else None,
                              seasonal_periods=sp).fit().forecast(h)), "holt-winters"
        except Exception:
            k = np.polyfit(range(len(series)), series.values, 1); return k[0] * np.arange(len(series), len(series) + h) + k[1], "linear-trend"
    hold = max(2, len(y) // 5); pred, method = fit(y.iloc[:-hold], hold); act = y.iloc[-hold:].values
    mape = float(np.mean(np.abs((act - pred) / np.where(act == 0, 1, act))) * 100)
    fc, _m = fit(y, int(periods)); idx = pd.period_range(y.index[-1] + 1, periods=int(periods), freq=freq)
    rows = [{"name": str(i), "value": v} for i, v in y.items()] + [{"name": str(i) + " (fc)", "value": v} for i, v in zip(idx, fc)]
    return _ev(s, "forecast", {"date_col": date_col, "metric": metric, "periods": periods, "freq": freq},
               {"method": method, "backtest_mape_pct": mape, "history_periods": len(y), "filled_gap_periods": gaps, "rows": rows,
                "forecast_only": [r for r in rows if "(fc)" in r["name"]],
                "reliability": "low" if mape > 25 else "medium" if mape > 10 else "good"})

def what_if(s, target, driver, pct_change, **_):
    d = s.work[[_col(s, target).name, _col(s, driver).name]].dropna()
    if len(d) < 10: raise ValueError("not enough rows for a what-if estimate")
    k = np.polyfit(d[driver], d[target], 1); r2 = float(np.corrcoef(d[driver], d[target])[0, 1] ** 2)
    base = float(d[target].sum()); delta = float(k[0] * d[driver].sum() * pct_change / 100)
    return _ev(s, "what_if", {"target": target, "driver": driver, "pct_change": pct_change},
               {"baseline_total": base, "estimated_change": delta, "new_total": base + delta, "r_squared": r2,
                "warning": "weak relationship - indicative only" if r2 < .3 else None,
                "assumption": "linear relationship, other factors constant"})

def calc(s, op, a, b, a_evidence, b_evidence, label="", **_):
    """Derived numbers (change, ratio, share, percentage-point gap, mean) with provenance: both inputs must exist in the
    cited evidence, and the derivation (op + inputs) is recorded so it can be re-computed and audited later."""
    for v, e in ((a, a_evidence), (b, b_evidence)):
        if e not in s.evidence: raise ValueError(f"unknown evidence {e}")
        if s.evidence[e]["tool"] in ANALYTIC and s.evidence[e]["data_version"] != s.data_version: raise ValueError(f"{e} is stale (data changed); recompute it first")
        if not supported(float(v), 4, evidence_pool(s, [e])): raise ValueError(f"{v} is not a value in {e}")
    fn = _CALC_OPS.get(op)
    if fn is None: raise ValueError("op must be diff|sum|pct_change|ratio|share_pct|pct_points|mean")
    if op in ("pct_change", "ratio", "share_pct") and not b: raise ValueError(f"b must be non-zero for {op}")
    res = fn(float(a), float(b))
    return _ev(s, "calc", {"op": op, "a_evidence": a_evidence, "b_evidence": b_evidence}, {"op": op, "a": a, "b": b, "result": res, "label": label})

def compare_periods(s, date_col, metric, freq="M", agg="sum", **_):
    """Period-over-period comparison with an explicit guard against comparing a partial last period."""
    d = s.work.assign(_d=pd.to_datetime(_col(s, date_col), errors="coerce")).dropna(subset=["_d"])
    if d.empty: raise ValueError(f"{date_col} has no parseable dates")
    m = _col(s, metric).name
    g = d.groupby(d["_d"].dt.to_period(freq))
    y, n = g[m].agg(agg).sort_index(), g.size().sort_index()
    if len(y) < 2: raise ValueError("need at least two periods to compare")
    # An unfinished last period is detected two ways: far fewer records than usual, OR the data stops well before the period ends
    # (e.g. an export "to date" that ends on the 20th of a month): its total and change would be understated either way.
    last_p = y.index[-1]; span = (last_p.end_time - last_p.start_time).total_seconds()
    covered = ((d["_d"].max().normalize() + pd.Timedelta(days=1)) - last_p.start_time).total_seconds() / span if span else 1.0
    partial = bool((len(y) >= 4 and n.iloc[-1] < 0.5 * float(n.iloc[:-1].median())) or (len(y) >= 2 and covered < 0.9))
    chg = y.pct_change() * 100
    last, prev, first = float(y.iloc[-1]), float(y.iloc[-2]), float(y.iloc[0])
    res = {"freq": freq, "agg": agg, "periods": len(y), "first_period": str(y.index[0]), "last_period": str(y.index[-1]), "previous_period": str(y.index[-2]),
           "first_value": first, "last_value": last, "previous_value": prev, "last_vs_previous_abs": last - prev,
           "last_vs_previous_pct": (last - prev) / prev * 100 if prev else None,
           "first_to_last_pct": (last - first) / first * 100 if first else None,
           "best_period": str(y.idxmax()), "best_value": float(y.max()), "worst_period": str(y.idxmin()), "worst_value": float(y.min()),
           "average_per_period": float(y.mean()), "last_period_is_partial": partial, "last_period_coverage_pct": round(min(1.0, covered) * 100, 1), "last_period_rows": int(n.iloc[-1]), "typical_period_rows": float(n.iloc[:-1].median()),
           "rows": [{"name": str(k), "value": v} for k, v in y.items()],
           "period_changes_pct": [{"name": str(k), "value": None if pd.isna(v) else v} for k, v in chg.items()]}
    if partial: res["warning"] = "The last period looks incomplete (fewer records than usual or data ending before the period does), so its total and change are probably understated; treat it as incomplete."
    return _ev(s, "compare_periods", {"date_col": date_col, "metric": metric, "freq": freq, "agg": agg}, res)

def seasonality(s, date_col, metric, **_):
    """Does a calendar-month pattern repeat across years? Seasonal index = a calendar month's average monthly total / the overall
    monthly average x 100. Reports in how many complete years the same month was the peak, so one-off peaks are not called seasonal."""
    d = s.work.assign(_d=pd.to_datetime(_col(s, date_col), errors="coerce")).dropna(subset=["_d"])
    m = _col(s, metric).name
    y = d.groupby(d["_d"].dt.to_period("M"))[m].sum().sort_index()
    full = y.reindex(pd.period_range(y.index.min(), y.index.max(), freq="M"), fill_value=0) if len(y) else y
    if len(full) < 18: raise ValueError(f"Only {len(full)} months - need at least 18 to judge seasonality")
    years = sorted({p.year for p in full.index}); mean_all = float(full.mean())
    idx = full.groupby(full.index.month).mean() / mean_all * 100
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    peaks = {}
    for yr in years:
        part = full[[p.year == yr for p in full.index]]
        if len(part) == 12: peaks[yr] = int(part.idxmax().month)
    modal = max(set(peaks.values()), key=list(peaks.values()).count) if peaks else int(idx.idxmax())
    repeats = sum(1 for v in peaks.values() if v == modal)
    trough = int(idx.idxmin())
    return _ev(s, "seasonality", {"date_col": date_col, "metric": metric},
               {"rows": [{"name": names[k - 1], "value": float(v)} for k, v in idx.items()],
                "peak_month": names[int(idx.idxmax()) - 1], "peak_index": float(idx.max()), "trough_month": names[trough - 1], "trough_index": float(idx.min()),
                "complete_years": len(peaks), "years_with_same_peak": int(repeats), "modal_peak_month": names[modal - 1],
                "repeats": bool(len(peaks) >= 2 and repeats == len(peaks)), "monthly_average": mean_all,
                "note": "index 100 = an average month; computed from monthly totals"})

def ratio_by_group(s, group_by, numerator, denominator, top_n=10, min_rows=5, freq=None, as_pct=True, **_):
    """Group-level ratio of two column totals: margin (profit/sales, as_pct), marketing efficiency (revenue/spend, as_pct=False)...
    With ``freq`` (D/W/M/Q/Y) and a date column in ``group_by`` the groups are periods in chronological order."""
    g = _col(s, group_by); num, den = _col(s, numerator), _col(s, denominator)
    for c in (num, den):
        if not pd.api.types.is_numeric_dtype(c): raise ValueError(f"{c.name} must be numeric")
    if freq: g = pd.to_datetime(g, errors="coerce").dt.to_period(freq)
    d = pd.DataFrame({"g": g, "n": num, "d": den}).dropna()
    k = 100.0 if as_pct else 1.0
    agg = d.groupby("g").agg(n=("n", "sum"), d=("d", "sum"), rows=("n", "size"))
    total_groups = len(agg); agg = agg[(agg["rows"] >= int(min_rows)) & (agg["d"] != 0)]
    if agg.empty: raise ValueError("no group has enough rows and a non-zero denominator")
    agg["ratio"] = agg["n"] / agg["d"] * k
    ranked = agg.sort_values("ratio", ascending=False)
    overall = float(d["n"].sum() / d["d"].sum() * k) if d["d"].sum() else None
    shown = agg.sort_index() if freq else ranked.head(int(top_n))
    return _ev(s, "ratio_by_group", {"group_by": group_by, "numerator": numerator, "denominator": denominator, "freq": freq, "as_pct": as_pct},
               {"rows": [{"name": str(i), "value": float(r["ratio"]), "numerator_total": float(r["n"]), "denominator_total": float(r["d"]), "records": int(r["rows"])} for i, r in shown.iterrows()],
                "overall_ratio" + ("_pct" if as_pct else ""): overall, "unit": "percent" if as_pct else "ratio",
                "groups_total": total_groups, "groups_ranked": len(agg), "highest": str(ranked.index[0]), "highest_value": float(ranked["ratio"].iloc[0]),
                "lowest": str(ranked.index[-1]), "lowest_value": float(ranked["ratio"].iloc[-1]),
                "spread": float(ranked["ratio"].iloc[0] - ranked["ratio"].iloc[-1]),
                "note": "top_n subset" if (not freq and len(agg) > len(shown)) else None})

# ------------------------------------------------------------------ visualization + validated findings
def create_chart(s, evidence_id, chart_type, title, description, **_):
    ev = s.evidence.get(evidence_id)
    if not ev or "rows" not in ev["result"]: raise ValueError("evidence_id must reference a result containing 'rows'")
    if ev["data_version"] != s.data_version: raise ValueError("that evidence is stale (data changed since); recompute it first")
    rows = ev["result"]["rows"]
    if len(rows) > 60: raise ValueError("too many points for a chart; aggregate further")
    if not rows: raise ValueError("evidence has no rows to chart")
    for c in s.charts:                      # one chart per evidence: the same data must never be drawn twice
        if c["evidence_id"] == evidence_id or c["title"].strip().lower() == str(title).strip().lower():
            return {"status": "chart_exists", "total_charts": len(s.charts), "note": "A chart for this evidence/title already exists; not added again."}
    s.charts.append({"type": chart_type, "title": title, "description": description, "dataKey": "value", "data": rows, "evidence_id": evidence_id})
    return {"status": "chart_created", "total_charts": len(s.charts)}

def _dec(n):
    t = repr(float(n)); return 6 if "e" in t else (0 if t.endswith(".0") else len(t.split(".")[1]))

def _kpi_ok(v, pool):
    """KPI display strings like '$128,430', '14.2%', '1.2M' must match the cited evidence (rounding allowed)."""
    m = re.search(r"(-?\d[\d,]*\.?\d*)\s*([kKmMbB])?(?![A-Za-z])", str(v).translate(_AR))
    if not m: return True
    raw = m.group(1).replace(",", ""); x = float(raw); dec = len(raw.split(".")[1]) if "." in raw else 0
    mult = {"k": 1e3, "m": 1e6, "b": 1e9}.get((m.group(2) or "").lower(), 1); xv = x * mult
    tol = 0.5 * 10 ** (-dec) * mult + 1e-9
    return any(abs(xv - p) <= max(tol, abs(p) * 1e-4) or abs(xv - p * 100) <= max(tol, abs(p) * 1e-4)
               or abs(xv * 100 - p) <= max(tol, abs(p) * 1e-4) for p in pool)

CONF_ORDER = {"high": 0, "limited": 1, "exploratory": 2}

def _confidence_for(s, ids):
    """Confidence is DERIVED from the evidence an insight rests on, never self-declared, so the AI agent and the offline engine
    cannot overclaim. Returns (tier, [limitation sentences built only from evidence values]).
      high         - direct computations on the data (totals, rankings, ratios, period changes)
      limited      - important, but rests on something that needs care: weak forecast, incomplete period, flagged records awaiting verification
      exploratory  - associations, scenarios and unstable patterns: worth investigating, not established"""
    tier, lim = "high", []
    def bump(t_):
        nonlocal tier
        if CONF_ORDER[t_] > CONF_ORDER[tier]: tier = t_
    for e in ids:
        ev = s.evidence.get(e)
        if not ev: continue
        r, tool = ev["result"], ev["tool"]
        if tool == "forecast":
            rel = r.get("reliability")
            if rel in ("low", "medium"): bump("limited")
            lim.append(f"Projection, not a fact. Backtest error {round(float(r.get('backtest_mape_pct') or 0), 1)}% (reliability: {rel}) over {r.get('history_periods', 'the available')} periods of history"
                       + ("; treat the figures as a rough direction only." if rel == "low" else "; use it as a guide, not a target."))
        elif tool == "what_if":
            bump("exploratory"); lim.append("A scenario calculation based on an assumed relationship, not an observed outcome.")
        elif tool == "correlations":
            bump("exploratory"); lim.append("An association between columns; it does not show that one causes the other.")
        elif tool == "seasonality" and not r.get("repeats"):
            bump("exploratory"); lim.append(f"The same peak month appeared in {r.get('years_with_same_peak')} of {r.get('complete_years')} complete years, so the pattern is not established.")
        elif tool == "compare_periods" and r.get("last_period_is_partial"):
            bump("limited"); lim.append(f"The latest period is incomplete (the data covers {r.get('last_period_coverage_pct')}% of it, {r.get('last_period_rows')} records versus a typical {round(float(r.get('typical_period_rows') or 0))}), so its change is probably understated.")
        elif tool == "inspect_rows":
            bump("limited"); lim.append("Flagged records have not been verified against the source system.")
        elif tool == "aggregate" and r.get("note") == "top_n subset":
            pass
    return tier, list(dict.fromkeys(lim))

def _link_derived(s, ins, ids, text_fields, errors, idx):
    """Resolve numbers that are not in the cited evidence but ARE the registered output of a calc whose inputs come from
    evidence. The calc evidence is attached to the insight (provenance), nothing is relaxed: an unregistered number still fails."""
    pool = evidence_pool(s, ids); linked = []
    for field_name in text_fields:
        for v, dec in unverified_pairs(ins.get(field_name, "") or "", pool):
            eid = find_derivation(s, v, dec)
            if eid:
                if eid not in ids: ids.append(eid); linked.append(eid)
                pool = evidence_pool(s, ids)
    if linked: ins["auto_linked_evidence"] = linked
    return pool

def submit_findings(s, summary, kpis, insights, recommendations, **_):
    errors = []; used = {e["tool"] for e in s.evidence.values()}
    for t in ("profile_dataset", "detect_issues"):
        if t not in used: errors.append(f"call {t} before submitting")
    if s.dirty: errors.append("data changed since the last check: call verify_cleaning first")
    if not insights: errors.append("at least one insight is required")
    for i, k in enumerate(kpis):
        e = k.get("evidence_id")
        if e not in s.evidence: errors.append(f"kpi[{i}] needs a valid evidence_id"); continue
        if s.evidence[e]["tool"] in ANALYTIC and s.evidence[e]["data_version"] != s.data_version: errors.append(f"kpi[{i}]: {e} is stale, recompute"); continue
        if not _kpi_ok(k.get("value"), evidence_pool(s, [e])): errors.append(f"kpi[{i}] value {k.get('value')} not found in {e}")
    cited_all = set()
    for i, ins in enumerate(insights):
        ids = list(ins.get("evidence_ids") or [])
        if not ids or any(e not in s.evidence for e in ids): errors.append(f"insight[{i}]: missing/invalid evidence_ids"); continue
        pool = _link_derived(s, ins, ids, ("text", "interpretation", "action"), errors, i)
        ins["evidence_ids"] = ids; cited_all |= set(ids)
        for e in ids:
            if s.evidence[e]["tool"] in ANALYTIC and s.evidence[e]["data_version"] != s.data_version:
                errors.append(f"insight[{i}]: {e} was computed before the data changed; recompute it")
        for n in ins.get("claimed_numbers", []):
            if not supported(float(n), _dec(n), pool):
                eid = find_derivation(s, float(n), _dec(n))
                if eid: ids.append(eid); pool = evidence_pool(s, ids); ins["evidence_ids"] = ids; cited_all.add(eid)
                else: errors.append(f"insight[{i}]: claimed number {n} not found in cited evidence")
        tier, auto_lim = _confidence_for(s, ids)
        asked = ins.get("confidence") if ins.get("confidence") in CONF_ORDER else "high"
        ins["confidence"] = tier if CONF_ORDER[tier] >= CONF_ORDER[asked] else asked      # evidence can lower confidence; claims cannot raise it
        have = ins.get("limitations")
        if auto_lim and not have: ins["limitations"] = " ".join(auto_lim)
        elif auto_lim and have: ins["limitations"] = have if all(a[:30] in have for a in auto_lim) else have + " " + " ".join(auto_lim)
        for field_name, label in (("text", "text"), ("interpretation", "interpretation"), ("action", "action"), ("limitations", "limitations")):
            bad = unverified(ins.get(field_name, "") or "", pool)
            if bad: errors.append(f"insight[{i}]: {label} contains numbers not in cited evidence: {bad} (derive them with the calc tool from evidence, then cite the calc evidence)")
    bad = unverified(summary, fact_pool(s))
    if bad: errors.append(f"summary contains unsupported numbers: {bad}")
    if errors:
        s.metrics.setdefault("rejected_claims", []).extend(errors[:8])         # surfaced to the user: unsupported claims are caught, not hidden
        return {"status": "rejected", "errors": errors, "action": "fix the issues and resubmit"}
    caveats = []
    if s.pending: caveats.append(f"{len(s.pending)} proposed cleaning operation(s) were not applied; results use the data as it stands.")
    for e in cited_all:
        r = s.evidence[e]["result"]
        if s.evidence[e]["tool"] == "forecast" and r.get("reliability") == "low": caveats.append(f"Forecast ({e}) has low reliability (backtest MAPE {r.get('backtest_mape_pct')}%).")
        if s.evidence[e]["tool"] == "what_if" and r.get("warning"): caveats.append(f"What-if ({e}): {r['warning']}.")
        if s.evidence[e]["tool"] == "compare_periods" and r.get("last_period_is_partial"): caveats.append(f"Period comparison ({e}): the last period looks incomplete ({r.get('last_period_rows')} records vs a typical {r.get('typical_period_rows')}); its change is probably understated.")
    for a in s.audit:
        if a.get("op") == "parse_dates" and (a.get("ambiguous_resolved") or a.get("ambiguous_guessed")):
            col = a["params"].get("column"); conv = ", ".join(f"'{k}' -> {v}" for k, v in (a.get("date_conventions") or {}).items())
            if a.get("ambiguous_resolved"): caveats.append(f"{col}: {a['ambiguous_resolved']} dates had an ambiguous day/month order; resolved with the order inferred from unambiguous dates of the same pattern ({conv}).")
            if a.get("ambiguous_guessed"): caveats.append(f"{col}: {a['ambiguous_guessed']} dates have an ambiguous day/month order with no evidence; read as month-first. Please confirm.")
    soft = [f"recommendation[{i}] mentions numbers not found in evidence: {b}" for i, r in enumerate(recommendations)
            if (b := unverified(r.get("reasoning", "") + " " + r.get("title", ""), fact_pool(s)))]
    s.findings_version += 1
    s.findings = {"summary": summary, "kpis": kpis, "insights": insights, "recommendations": recommendations,
                  "caveats": caveats, "soft_warnings": soft}
    return {"status": "accepted", "note": "An independent reviewer will check the findings."}

DISPATCH = {f.__name__: f for f in [profile_dataset, detect_issues, inspect_rows, propose_cleaning, verify_cleaning, kpi, aggregate,
            correlations, distribution, forecast, what_if, calc, compare_periods, ratio_by_group, seasonality, create_chart, submit_findings]}

# ------------------------------------------------------------------ OpenAI-format tool schemas
S, N, B = {"type": "string"}, {"type": "number"}, {"type": "boolean"}
E = lambda *v: {"type": "string", "enum": list(v)}
def _t(name, desc, props, req=()):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": list(req)}}}
OPENAI_TOOLS = [
 _t("profile_dataset", "Columns, dtypes, semantic types, missing %, sample values. Call FIRST.", {}),
 _t("detect_issues", "Find duplicates, missing, outliers, negatives, wrong formats. Detection only; changes nothing.", {}),
 _t("inspect_rows", "Investigate flagged rows BEFORE deciding (why is Profit negative? are big values typos or real?).",
    {"condition": E("missing", "negative", "duplicate", "outlier", "extreme_outlier"), "column": S, "limit": N}, ["condition"]),
 _t("propose_cleaning", "Propose a cleaning operation. Safe ops (strip_whitespace, parse_dates, cast_numeric) run automatically. "
    "Sensitive ops (drop_duplicates, impute, drop_missing_rows, cap_outliers) are QUEUED for user approval with a dry-run preview.",
    {"operation": E(*sorted(SAFE_OPS | SENSITIVE_OPS)),
     "params": {"type": "object", "properties": {"column": S, "subset": {"type": "array", "items": S},
                "method": E("median", "mean", "mode", "constant"), "value": S, "dayfirst": B}},
     "reason": S}, ["operation", "reason"]),
 _t("verify_cleaning", "Compare row counts and numeric totals vs the original. Required after any data change.", {}),
 _t("kpi", "Single headline number (sum/mean/median/min/max/count/nunique) of a column.",
    {"metric": S, "agg": E("sum", "mean", "median", "min", "max", "count", "nunique")}),
 _t("aggregate", "Group-by analysis. Use freq (D/W/M/Q/Y) on a date column for trends over time.",
    {"group_by": S, "metric": S, "agg": E("sum", "mean", "median", "count"), "top_n": N, "freq": S}, ["group_by"]),
 _t("correlations", "Top correlated numeric pairs.", {"min_abs": N}),
 _t("distribution", "Distribution of one column.", {"column": S}, ["column"]),
 _t("forecast", "Forecast a metric over time, with backtest error and reliability.",
    {"date_col": S, "metric": S, "periods": N, "freq": S}, ["date_col", "metric"]),
 _t("what_if", "Scenario: change a driver by pct_change% and estimate the effect on a target.",
    {"target": S, "driver": S, "pct_change": N}, ["target", "driver", "pct_change"]),
 _t("calc", "Derived number (diff, sum, pct_change, ratio, share_pct) from two values taken from evidence. a and b must come from a_evidence/b_evidence.",
    {"op": E("diff", "sum", "pct_change", "ratio", "share_pct", "pct_points", "mean"), "a": N, "b": N, "a_evidence": S, "b_evidence": S, "label": S},
    ["op", "a", "b", "a_evidence", "b_evidence"]),
 _t("compare_periods", "Period-over-period comparison of a metric (first/last/previous/best/worst period, % changes) and a warning when the last period is incomplete. Use it for growth questions.",
    {"date_col": S, "metric": S, "freq": S, "agg": E("sum", "mean", "median", "count")}, ["date_col", "metric"]),
 _t("ratio_by_group", "Ratio of two column totals per group as a percentage: margin (profit/sales), marketing efficiency (revenue/spend), cost ratio. Reports the overall ratio too.",
    {"group_by": S, "numerator": S, "denominator": S, "top_n": N, "min_rows": N}, ["group_by", "numerator", "denominator"]),
 _t("seasonality", "Does a calendar-month pattern repeat across years? Seasonal index per month and in how many complete years the same month was the peak. Needs 18+ months.",
    {"date_col": S, "metric": S}, ["date_col", "metric"]),
 _t("create_chart", "Create a chart from an existing evidence_id (never from invented numbers).",
    {"evidence_id": S, "chart_type": E("bar", "line", "area", "pie"), "title": S, "description": S},
    ["evidence_id", "chart_type", "title", "description"]),
 _t("submit_findings", "Submit final KPIs/insights/recommendations. Rejected unless every KPI/insight cites valid, fresh evidence and every number matches it.",
    {"summary": S,
     "kpis": {"type": "array", "items": {"type": "object", "properties": {"title": S, "value": S, "change": S, "icon": E("dollar", "activity", "database"), "evidence_id": S}, "required": ["title", "value", "evidence_id"]}},
     "insights": {"type": "array", "items": {"type": "object", "properties": {"text": S, "interpretation": S, "action": S, "limitations": S, "confidence": E("high", "limited", "exploratory"), "evidence_ids": {"type": "array", "items": S}, "claimed_numbers": {"type": "array", "items": N}}, "required": ["text", "evidence_ids"]}},
     "recommendations": {"type": "array", "items": {"type": "object", "properties": {"title": S, "reasoning": S}, "required": ["title", "reasoning"]}}},
    ["summary", "kpis", "insights", "recommendations"]),
]