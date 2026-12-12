"""Durable analyses: an uploaded file and everything verified about it survive restarts and back the History view.

Layout (per session):  <SESSION_STORE_DIR>/<sid>/original.<ext>   the uploaded bytes, untouched
                       <SESSION_STORE_DIR>/<sid>/state.json       findings, charts, evidence, audit log, chat transcript
The working dataframe is NOT stored: it is rebuilt by replaying the applied audit entries over the original, so the saved audit
log is the proof of every change. Writes are atomic. Session ids are validated before touching the filesystem.
"""
import json
import logging
import math
import os
import re
import shutil
import stat
import time

import numpy as np
import pandas as pd

from app.core import settings
from . import tools as T
from .ingest import parse_upload
from .state import Session, SESSIONS, STATUS_DONE, fingerprint, sha256_bytes

log = logging.getLogger("basrar")
SCHEMA_VERSION = 2          # v1 states (no checksum/fingerprint) still load, flagged as "unverified"
_SID = re.compile(r"^[0-9a-f]{20}$")


class SessionIntegrityError(Exception):
    """The saved evidence trail cannot be trusted (original altered, or replay no longer reproduces the analysed data).
    The session is NOT restored: showing numbers that no longer match their data would be worse than showing nothing."""

_PERSIST_METRICS = ("lang", "offline", "offline_forced", "fallback_reason", "offline_notes", "rejected_claims", "models_used", "rejections", "critic_rounds", "offline_not_possible")


def _dir(sid):
    if not _SID.match(str(sid)): raise ValueError("invalid session id")
    return os.path.join(settings.SESSION_STORE_DIR, sid)


def _plain(o):
    if isinstance(o, dict): return {str(k): _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)): return [_plain(x) for x in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)): return None if (math.isnan(o) or math.isinf(o)) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp, pd.Period)): return str(o)
    return o if isinstance(o, (str, int, bool)) or o is None else str(o)


def _write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: f.write(text)
    os.replace(tmp, path)


def save_original(s: Session, raw: bytes):
    """Store the uploaded bytes untouched and read-only. Its SHA-256 is recorded and re-checked on every restore."""
    d = _dir(s.id); os.makedirs(d, mode=0o700, exist_ok=True)
    ext = os.path.splitext(s.filename or "")[1].lower() or ".csv"
    path = os.path.join(d, "original" + ext)
    if os.path.exists(path): raise FileExistsError("the original of a session is immutable and already exists")
    with open(path, "wb") as f: f.write(raw)
    try: os.chmod(path, stat.S_IRUSR)                # read-only: nothing in the application ever rewrites it
    except OSError: pass
    s.original_sha256 = sha256_bytes(raw)
    save_state(s)


def save_state(s: Session):
    """Persist everything needed to show the analysis again. Atomic (temp file + rename) with a rolling .bak of the previous good
    state, so a crash mid-write can never leave a half-written file. Failures never break the request."""
    try:
        d = _dir(s.id); os.makedirs(d, mode=0o700, exist_ok=True)
        state = {"schema_version": SCHEMA_VERSION, "id": s.id, "owner_id": s.owner_id, "filename": s.filename, "goal": s.goal, "created": s.created,
                 "touched": time.time(), "status": s.status, "original_sha256": s.original_sha256, "data_fingerprint": fingerprint(s.work),
                 "audit": s.audit, "evidence": s.evidence, "charts": s.charts, "findings": s.findings, "last_good": s.last_good,
                 "chat_log": s.chat_log, "data_version": s.data_version, "findings_version": s.findings_version, "reviewed_version": s.reviewed_version,
                 "quality_before": s.quality_before, "baseline": s.baseline, "rows_now": len(s.work), "rows_original": len(s.original),
                 "pending": s.pending, "metrics": {k: s.metrics[k] for k in _PERSIST_METRICS if k in s.metrics}}
        path = os.path.join(d, "state.json")
        if os.path.isfile(path):
            try: shutil.copyfile(path, path + ".bak")
            except OSError: pass
        _write_atomic(path, json.dumps(_plain(state), ensure_ascii=False))
        return True
    except Exception as e:
        log.warning("could not persist session %s: %s", s.id, e)
        return False


def _original_path(sid):
    d = _dir(sid)
    for f in os.listdir(d):
        if f.startswith("original."): return os.path.join(d, f)
    return None


def _read_state(d):
    """state.json, falling back to the rolling backup if the primary is unreadable (e.g. disk full / killed mid-copy)."""
    for name in ("state.json", "state.json.bak"):
        path = os.path.join(d, name)
        if not os.path.isfile(path): continue
        try:
            with open(path, encoding="utf-8") as f: st = json.load(f)
            if name.endswith(".bak"): log.warning("session %s restored from its backup state", os.path.basename(d))
            return st
        except (OSError, ValueError): continue
    return None


def load(sid) -> Session | None:
    """Rebuild a session from disk and PROVE the rebuild is faithful:
      1. the original file's checksum must match the one recorded at upload;
      2. the applied audit entries are replayed in their exact recorded order, and every step must reproduce its recorded row counts;
      3. the rebuilt data's fingerprint must equal the fingerprint recorded when the findings were produced.
    Any mismatch raises SessionIntegrityError instead of presenting results that no longer describe their data.
    Returns None when nothing is saved. Never runs an analysis and never writes to the audit log."""
    try: d = _dir(sid)
    except ValueError: return None
    if not os.path.isdir(d): return None
    st = _read_state(d); op = _original_path(sid)
    if not (st and op): return None
    with open(op, "rb") as f: raw = f.read()
    saved_sha = st.get("original_sha256")
    if saved_sha and sha256_bytes(raw) != saved_sha:
        raise SessionIntegrityError("The saved original file no longer matches its recorded checksum, so this analysis cannot be restored safely.")
    df = parse_upload(raw, st.get("filename") or op)
    s = Session(id=sid, original=df.copy(), work=df.copy(), filename=st.get("filename", ""), goal=st.get("goal", ""), owner_id=st.get("owner_id"))
    s.original_sha256 = saved_sha or sha256_bytes(raw); s.created = st.get("created", s.created)
    audit = st.get("audit", [])
    for i, a in enumerate(x for x in audit if x.get("decision") != "rejected" and "op" in x and "rows_after" in x):    # exact recorded order
        before = len(s.work)
        T._execute(s, a["op"], a.get("params") or {}, a.get("approved_by", "replay"))
        if (a.get("rows_before") is not None and before != a["rows_before"]) or (a.get("rows_after") is not None and len(s.work) != a["rows_after"]):
            raise SessionIntegrityError(f"Replay diverged at step {i + 1} ({a['op']}): expected {a.get('rows_before')} -> {a.get('rows_after')} rows, got {before} -> {len(s.work)}.")
    want = st.get("data_fingerprint")
    if want and fingerprint(s.work) != want:
        raise SessionIntegrityError("The cleaned data rebuilt from the audit log does not match the data the results were computed on.")
    if not want: s.metrics["rehydrate_unverified"] = True          # state written before integrity checks existed (schema v1)
    s.audit = audit; s.evidence = st.get("evidence", {}); s.charts = st.get("charts", []); s.findings = st.get("findings", {})
    s.last_good = st.get("last_good", {}); s.chat_log = st.get("chat_log", []); s.data_version = st.get("data_version", s.data_version)
    s.findings_version = st.get("findings_version", 0); s.reviewed_version = st.get("reviewed_version", 0)
    s.quality_before = st.get("quality_before") or s.quality_before; s.baseline = st.get("baseline") or s.baseline
    s.pending = st.get("pending", {}); s.dirty = False
    s.status = st.get("status", STATUS_DONE)
    if s.status == "running": s.status = "failed"          # the process died mid-run: the last completed result is still intact
    s.metrics.update(st.get("metrics", {}))
    SESSIONS[sid] = s
    return s


def list_for(owner_id, limit=50):
    out = []
    base = settings.SESSION_STORE_DIR
    if not os.path.isdir(base): return out
    for sid in os.listdir(base):
        if not _SID.match(sid): continue
        try:
            with open(os.path.join(base, sid, "state.json"), encoding="utf-8") as f: st = json.load(f)
        except Exception: continue
        if st.get("owner_id") != owner_id: continue
        view = st.get("findings") or (st.get("last_good") or {}).get("findings") or {}
        out.append({"session_id": sid, "filename": st.get("filename"), "created": st.get("created"), "status": st.get("status"),
                    "rows": st.get("rows_original"), "mode": view.get("mode", "ai") if view else None, "summary": (view.get("summary") or "")[:160],
                    "has_results": bool(view), "kpis": (view.get("kpis") or [])[:2]})
    return sorted(out, key=lambda x: x["created"] or 0, reverse=True)[:limit]


def delete(sid):
    SESSIONS.pop(sid, None)
    try: d = _dir(sid)
    except ValueError: return False
    if os.path.isdir(d): shutil.rmtree(d, ignore_errors=True); return True
    return False


def purge_expired():
    """Retention: guest analyses are removed after GUEST_RETENTION_HOURS, registered users' after USER_RETENTION_DAYS."""
    base = settings.SESSION_STORE_DIR; n = 0
    if not os.path.isdir(base): return 0
    now = time.time()
    for sid in os.listdir(base):
        if not _SID.match(sid): continue
        try:
            with open(os.path.join(base, sid, "state.json"), encoding="utf-8") as f: st = json.load(f)
        except Exception: continue
        age = now - (st.get("touched") or st.get("created") or now)
        limit = settings.GUEST_RETENTION_HOURS * 3600 if str(st.get("owner_id", "")).startswith("guest:") else settings.USER_RETENTION_DAYS * 86400
        if age > limit and delete(sid): n += 1
    return n
