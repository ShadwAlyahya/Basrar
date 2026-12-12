# Basrar release-readiness audit (December 2026)

Scope: the complete product (accounts, guest mode, upload, data quality, approvals, AI and rule-based analysis, evidence guard, Ask-your-data,
dashboard, history/restoration, PDF, Arabic/English, responsive, security, deployment). Method: automated tests, mutation checks, a real-browser
audit against the real stack, accessibility scanning, dependency and secret scanning.

## 1. Results

| Check | Result |
|---|---|
| Backend tests (clean venv built only from `requirements.txt`) | **91 passed, 0 failed** |
| Offline analytical evaluation (5 deliberately messy datasets) | **28 / 28** |
| Browser: guest journey (`e2e/main.py`) | **15 / 15**, 0 console errors |
| Browser: registered user, restart, isolation, reset, delete, guest quota (`e2e/users.py`) | **8 / 8** |
| Browser: AI available, outage mid-session, AI-mode PDF, re-run (`e2e/ai.py`, scripted analyst) | **7 / 7**, 0 console errors |
| Accessibility, axe-core WCAG 2.1 A/AA, 8 screens incl. Arabic RTL and mobile (`e2e/a11y.py`) | **0 violations** |
| Frontend lint / build | clean / builds; entry bundle 1,476 kB → 380 kB (code-split) |
| `npm audit` / `pip-audit` (project dependencies) | **0 / 0** known vulnerabilities |
| Hard-coded secrets scan | none found |
| Mutation checks (safeguard deliberately disabled, a test must fail) | auth 5/5; persistence 4/4 (replay verification is two independent checks, so a test fails only when both are disabled, by design) |

## 2. Defects found and fixed during the audit

*Critical / security:* the entire analysis API was unauthenticated and sessions had no owner; "login" was a client-side flag with a hard-coded name;
JWT secret was in source; password reset could never be completed (code never stored); verification codes lived in memory without expiry or attempt limit;
CORS allowed `*` with credentials; `python-jose`, `bcrypt`, `email-validator` were missing from `requirements.txt`; PyJWT/dompurify vulnerable versions;
spreadsheet-formula injection guard was a no-op on pandas 3; legacy `/datasets` route crashed on its own model, read unlimited uploads into memory and overwrote files.

*Data integrity:* analyses lived only in memory (lost on restart); a failed re-run could blank the dashboard; duplicate column headers were silently renamed (the
check could never fire); a real `Marketing_Spend` column was dropped as an "identifier", silently skipping marketing analysis; the SQL Server schema was not creatable on a fresh
database (unbounded indexed `VARCHAR(max)`).

*Analytical correctness:* correct derived numbers (e.g. `65.0`) were rejected for lack of linking, and "fell 12.5%" failed against −12.5 (both fixed without relaxing the guard:
an unregistered or non-reproducible number is still rejected; tests assert it); charts duplicated when an AI run failed over to the offline engine; per-unit columns (price) could be
summed as the headline metric; an export ending mid-month produced a false "sales fell 33%" recommendation (now detected from calendar coverage); weak forecasts are now kept and labelled instead of ranked out.

*UI / UX:* a stray "000" rendered during approvals (pre-existing: a numeric `hasResult`); the quality table lost its "after" column on mobile; no language switch on the dashboard; Arabic
headings in the PDF were garbled (global negative letter-spacing breaks Arabic joining in html2canvas); duplicate executive-summary text; contrast failures (5 colour pairs); forgot-password had no screen to enter the code.

## 3. Residual risks and limitations (all disclosed)

1. **Not verified with real infrastructure:** SQL Server/Azure SQL/PostgreSQL connections (DDL compile and SQLite only), Docker builds, SMTP delivery, live Gemini/OpenRouter calls, TLS proxy.
2. **Single-process state:** one API worker per instance; running-analysis state, locks and rate limits are in-process (see `DEPLOYMENT.md` §6). Horizontal scale needs sticky routing or a shared store (not implemented).
3. **Findings are written in the language of the run.** The UI offers a one-click re-run in the other language, and PDFs say when languages differ; findings are not machine-translated.
4. **AI data exposure:** with AI keys set, aggregates and small row samples go to the provider; prompt injection through file contents is bounded by design (approval gate, evidence verification) but not eliminated.
5. **At-rest encryption** of uploaded files is the host's responsibility (encrypted volume).
6. **Scale:** analysis is in-memory (2 M row cap, 50 MB default). Not load-tested.
7. **Testing gaps:** Chrome only; no Safari/Firefox, no screen-reader or keyboard-only session beyond the automated scan; PDF built from rasterised blocks (text is not selectable).
8. **No schema-migration tool**; the legacy `/datasets` routes are retained but unused by the web app.
9. Legal documents (privacy notice, terms) are not provided.

## 4. Assessment

The product is **feature-complete and verified for a controlled launch (beta or staged rollout)** on infrastructure you operate. It is **not yet verified as production-ready**:
that claim requires the checks in §3.1 to be completed against your real database, e-mail, AI provider and hosting (the go-live checklist in `DEPLOYMENT.md` §8 lists each), plus a privacy notice.
