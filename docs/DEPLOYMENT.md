# Deploying Basrar to production

This guide is written to be honest about what has and has not been verified. Read **§9 (Verification status)** before you launch.

## 1. What you need

| Component | Requirement |
|---|---|
| API host | Linux, Python 3.12, **2 GB RAM minimum** (files are analysed in memory; budget ~10× the file size per concurrent analysis), persistent disk |
| Web host | Any static host or the supplied nginx image |
| Database | One of: SQL Server / Azure SQL (default engine), PostgreSQL. Holds **accounts and security counters only**, not analysis data |
| E-mail | An SMTP account (verification and password-reset codes). Without it, registration cannot send codes in production |
| TLS | HTTPS for both the web and API origins (the proxy example uses Let's Encrypt) |
| AI (optional) | `GEMINI_API_KEY` and/or `OPENROUTER_API_KEY`. Without keys the rule-based engine does everything |

## 2. Configuration (environment variables)

Copy `backend/.env.example` to `backend/.env`. Never commit it (it is git-ignored). **Required in production**; the API refuses to start otherwise:

| Variable | Purpose |
|---|---|
| `BASRAR_ENV=production` | Enforces the checks below, hides `/docs`, adds HSTS |
| `JWT_SECRET` | ≥ 32 random characters: `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Changing it signs everyone out |
| `DATABASE_URL` *or* `MSSQL_SERVER` (+`MSSQL_DATABASE`, `MSSQL_USER`, `MSSQL_PASSWORD`, `MSSQL_DRIVER`) | Database connection (see §3) |
| `CORS_ORIGINS` | The exact web origin(s), e.g. `https://app.example.com`. Never `*` |
| `SENDER_EMAIL`, `SENDER_PASSWORD`, `SMTP_SERVER`, `SMTP_PORT` | E-mail delivery |

Product limits (all optional): `GUEST_ENABLED`, `GUEST_MAX_ANALYSES` (3), `GUEST_MAX_UPLOAD_MB` (5), `GUEST_RETENTION_HOURS` (24),
`USER_MAX_UPLOAD_MB` (50), `USER_RETENTION_DAYS` (90), `ACCESS_TOKEN_MINUTES` (480), `SESSION_STORE_DIR`.
Set `GUEST_ENABLED=false` to require accounts. The web app is built with `VITE_API_URL=https://api.example.com` (see `frontend/.env.example`).

## 3. Database

The database is only used for accounts, one-time codes and login-attempt counters. Tables are created on first start and **existing tables are never altered**.

* **SQL Server (default).** Install *Microsoft ODBC Driver 18* on the host, create an empty database and a login with `db_owner` on it (or DDL rights for the first start, then reduce), and set either
  `MSSQL_SERVER/…` or a full `DATABASE_URL=mssql+pyodbc:///?odbc_connect=<url-encoded connection string>`.
  For Azure SQL use `Encrypt=yes;TrustServerCertificate=no`.
* **PostgreSQL.** `DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/basrar`.
* **Fresh database note.** The original models declared unbounded text columns that SQL Server cannot index (error 1919). They now declare lengths; this only affects *new* databases. A database created with the older schema keeps working unchanged.
* **No migration tool is included.** Adding or changing columns later needs a migration (e.g. Alembic) before you change the models.

## 4. Running it

**Docker (reference files supplied, not built during development: see §9):**
```bash
cp backend/.env.example backend/.env      # fill it in
PUBLIC_API_URL=https://api.example.com docker compose up -d --build
```
**Without Docker:** `pip install -r requirements.lock`, then `uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1` behind your proxy, under systemd; build the web app with `npm ci && npm run build` and serve `frontend/dist` as static files with an SPA fallback to `index.html`.

Reverse proxy requirements (see `deploy/nginx-proxy.conf`): TLS; `client_max_body_size` ≥ upload limit; **read/send timeouts ≥ 900 s** (an AI analysis can take minutes); forward `X-Forwarded-*`.

## 5. Data protection and retention

* **Where data lives.** `SESSION_STORE_DIR` holds each upload (read-only, checksummed) and its saved analysis. Put it on an encrypted, **backed-up** volume. Files are not encrypted by the application.
* **Retention.** An hourly job deletes guest analyses after `GUEST_RETENTION_HOURS` and registered users' after `USER_RETENTION_DAYS` of inactivity. Users can delete any analysis themselves (History or the dashboard), which removes the file and its saved state.
* **What the AI provider sees.** When an AI key is configured, tool results are sent to that provider: aggregates, statistics and **small samples of rows**. If your data must not leave your environment, configure no AI keys (everything still works on the rule-based engine) and say so in your privacy policy. Users see which mode produced their analysis.
* **Prompt injection.** Text inside an uploaded file reaches the AI analyst as data. Damage is bounded by design (data changes need explicit user approval; numbers are verified against recorded calculations; chat cannot change data), but treat this as a residual risk, not a solved one.
* Write a privacy notice covering: what is stored, for how long, the AI-provider disclosure above, and the deletion route. The product shows retention terms to users but is not a legal document.

## 6. Scaling limits (important)

Run **one API worker per instance** (the supplied command does). Saved analyses can be reopened by any instance that shares the volume, but the *running* state of an analysis, per-session locks and rate-limit counters live in one process's memory. Horizontal scaling therefore needs sticky routing at minimum, and a shared store (e.g. Redis) for locks and rate limits, which is **not implemented**. Very large files (>50 MB, or XLSX with extreme compression) are bounded by memory and the 2 M-row cap, not streamed.

## 7. Operations

* `GET /health` for liveness. Logs go to stdout; one-time codes are never logged in production.
* **Backups:** the database (accounts) and `SESSION_STORE_DIR` (analyses). A restore of the store is self-verifying: each analysis is checksum- and fingerprint-checked when opened, and refused with HTTP 409 if anything was altered.
* **Rotating `JWT_SECRET`** invalidates all sessions and any pending one-time codes.
* Dependency hygiene: `pip-audit` and `npm audit` were clean at release (Dec 2026); re-run them on every release. `requirements.lock` pins the tested versions.

## 8. Go-live checklist

- [ ] `BASRAR_ENV=production`; `JWT_SECRET` ≥ 32 chars; `CORS_ORIGINS` is exactly your web origin
- [ ] Database reachable; first start created the tables (`/health` is 200 and registration works)
- [ ] SMTP verified: register a real address and receive the code; try *Forgot password*
- [ ] HTTPS on both origins; HSTS present; upload of a file near the limit succeeds through the proxy
- [ ] Guest limits match your decision; try 4 guest analyses and a 6 MB guest file
- [ ] Volume mounted, encrypted and in the backup schedule; restore tested
- [ ] AI keys set (or deliberately omitted); run one analysis with AI and one with the AI key removed
- [ ] Privacy notice and terms published and linked
- [ ] `pip-audit` / `npm audit` re-run on the release build

## 9. Verification status (what was and was not tested)

**Verified in development:** 91 automated backend tests and 28 analytical evaluation checks (also passing from a clean virtual environment built only from `requirements.txt`); a real-browser (Chrome) audit of guest, registered, AI-available, AI-down, restart, isolation, reset, delete, PDF, Arabic/RTL and mobile journeys; WCAG 2.1 A/AA scan of every screen with zero violations; SQL Server and PostgreSQL DDL compiles with bounded keys; dependency audits clean; no hard-coded secrets.

**Not verified (needs your infrastructure or credentials):** a live **SQL Server / Azure SQL / PostgreSQL** connection (tests use SQLite); **Docker image builds** and `docker compose`; **SMTP delivery** to a real inbox; calls to the real **Gemini / OpenRouter** services (a scripted analyst stood in); TLS/proxy behaviour; behaviour under concurrent load and with very large files; screen-reader and keyboard-only testing beyond the automated scan; Safari/Firefox rendering and PDF export (tested in Chrome only).
