"""Session state. The ORIGINAL dataframe is never mutated.

A session separates three things that used to be mixed together:
  * the *live* working state (``work``, ``findings``, ``charts``) that a running analysis mutates,
  * the *lifecycle* ``status`` (idle -> running -> awaiting_approval -> completed | failed),
  * the *last good result* (``last_good``): a deep snapshot of the most recent completed analysis, so a failed or
    interrupted re-run can never leave the user with an empty dashboard.
"""
from dataclasses import dataclass, field
import copy, hashlib, os, threading, time, uuid
import pandas as pd

STATUS_IDLE, STATUS_RUNNING, STATUS_APPROVAL, STATUS_DONE, STATUS_FAILED = "idle", "running", "awaiting_approval", "completed", "failed"
SESSION_TTL_S = int(os.getenv("SESSION_TTL_SECONDS", str(6 * 3600)))
MAX_SESSIONS = int(os.getenv("MAX_LIVE_SESSIONS", "200"))


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fingerprint(df: pd.DataFrame) -> str:
    """Deterministic content hash of a dataframe (column names, dtypes, every cell, row order). Two dataframes with the same
    fingerprint hold the same data, which is how a replayed session proves it rebuilt exactly what was analysed."""
    h = hashlib.sha256()
    h.update("|".join(f"{c}:{df[c].dtype}" for c in df.columns).encode("utf-8"))
    h.update(pd.util.hash_pandas_object(df, index=False).values.tobytes())
    return h.hexdigest()[:32]


def _metrics():
    return {"steps": 0, "tool_calls": 0, "tool_errors": 0, "rejections": 0, "critic_rounds": 0,
            "nudges": 0, "llm_calls": 0, "models_used": {}, "tool_log": [], "started": time.time()}


@dataclass
class Session:
    id: str
    original: pd.DataFrame
    work: pd.DataFrame
    filename: str = ""
    goal: str = ""
    owner_id: str | None = None                     # user (or guest) that created the session; None only in unit tests
    original_sha256: str = ""                       # checksum of the uploaded bytes: the anchor every result is tied to
    created: float = field(default_factory=time.time)
    touched: float = field(default_factory=time.time)
    status: str = STATUS_IDLE
    audit: list = field(default_factory=list)       # every change + who approved it
    pending: dict = field(default_factory=dict)     # approval_id -> proposed sensitive action (+ dry-run preview)
    evidence: dict = field(default_factory=dict)    # E1.. -> tool outputs (the only source of truth for numbers)
    charts: list = field(default_factory=list)
    findings: dict = field(default_factory=dict)
    last_good: dict = field(default_factory=dict)   # snapshot of the last COMPLETED analysis (never overwritten by empty results)
    messages: list = field(default_factory=list)    # OpenAI-format history (provider-neutral)
    chat_log: list = field(default_factory=list)    # user-visible Ask-your-data transcript (survives reloads)
    baseline: dict = field(default_factory=dict)
    quality_before: dict = field(default_factory=dict)   # data-quality snapshot of the ORIGINAL file
    data_version: int = 0                           # bumps on every data change -> stale evidence is rejected
    dirty: bool = False                             # data changed since last verify_cleaning
    findings_version: int = 0
    reviewed_version: int = 0
    metrics: dict = field(default_factory=_metrics)
    report_cache: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    # ---- lifecycle helpers -------------------------------------------------------------------------------------
    def touch(self):
        self.touched = time.time()

    def begin_run(self):
        """Start a fresh analysis. Clears only the *live* state; ``last_good`` is preserved on purpose."""
        self.status = STATUS_RUNNING
        self.charts = []
        self.findings = {}
        self.pending = {}
        self.report_cache = {}
        self.metrics["offline"] = False
        self.touch()

    def provenance(self):
        """What exactly these results describe: the original file, the audit position and the cleaned data they were computed on."""
        return {"original_sha256": self.original_sha256, "data_fingerprint": fingerprint(self.work), "data_version": self.data_version,
                "audit_steps": len([a for a in self.audit if a.get("decision") != "rejected" and "rows_after" in a]),
                "rows_original": len(self.original), "rows_now": len(self.work)}

    def end_run(self):
        if self.pending: self.status = STATUS_APPROVAL
        elif self.findings: self.status = STATUS_DONE; self.findings["provenance"] = self.provenance(); self.commit()
        else: self.status = STATUS_FAILED
        self.touch()

    def commit(self):
        """Snapshot the completed analysis so it survives later failures, approvals and re-runs."""
        if not self.findings: return
        self.last_good = {
            "findings": copy.deepcopy(self.findings), "charts": copy.deepcopy(self.charts),
            "data_version": self.data_version, "findings_version": self.findings_version,
            "rows_now": len(self.work), "audit_len": len(self.audit), "ts": time.time(),
        }

    def view(self):
        """What the dashboard/report should show: the live result, else the last good one (flagged stale)."""
        if self.findings: return {"findings": self.findings, "charts": self.charts, "stale": False}
        if self.last_good: return {"findings": self.last_good["findings"], "charts": self.last_good["charts"], "stale": True}
        return {"findings": {}, "charts": [], "stale": False}

    @property
    def has_results(self):
        return bool(self.findings or self.last_good)


SESSIONS: dict[str, Session] = {}   # swap for Redis/DB later; see persistence.py for disk rehydration


def _evict():
    now = time.time()
    for sid in [k for k, v in SESSIONS.items() if now - v.touched > SESSION_TTL_S and not v.lock.locked()]:
        SESSIONS.pop(sid, None)
    if len(SESSIONS) > MAX_SESSIONS:
        for sid, _ in sorted(((k, v.touched) for k, v in SESSIONS.items() if not v.lock.locked()), key=lambda x: x[1])[:len(SESSIONS) - MAX_SESSIONS]:
            SESSIONS.pop(sid, None)


def quality_snapshot(df: pd.DataFrame) -> dict:
    """Facts about a dataframe's quality, computed (never hard-coded) so the dashboard can show before/after."""
    n = len(df)
    miss = {str(c): int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()}
    return {"rows": n, "columns": df.shape[1], "duplicates": int(df.duplicated().sum()),
            "missing_by_column": miss, "missing_cells": int(sum(miss.values()))}


def new_session(df: pd.DataFrame, filename: str, owner_id: str | None = None, raw: bytes | None = None) -> Session:
    _evict()
    s = Session(id=uuid.uuid4().hex[:12] + uuid.uuid4().hex[:8], original=df.copy(), work=df.copy(), filename=filename, owner_id=owner_id,
                original_sha256=sha256_bytes(raw) if raw is not None else "")
    s.baseline = {c: float(df[c].sum()) for c in df.select_dtypes("number").columns}
    s.quality_before = quality_snapshot(df)
    SESSIONS[s.id] = s
    return s


def log(s: Session, **entry):
    entry["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
    s.audit.append(entry)
