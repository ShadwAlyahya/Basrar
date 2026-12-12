# Browser release audit (real Chrome, real backend, real frontend)

These suites start the API and the Vite dev server themselves, with a throw-away SQLite database and session store, then drive
Chrome through the product the way a user would. No AI keys are set, so the AI-unavailable path is exercised genuinely; `ai_server.py`
substitutes a *scripted analyst* for Gemini to cover the AI-available path (touch `/tmp/basrar_ai_down` to simulate an outage).

```bash
pip install -r requirements.txt && python -m playwright install chromium     # or: export CHROME_PATH=/path/to/chrome
npm install axe-core                                                          # only for a11y.py
python main.py      # guest journey: upload, approvals, dashboard, chat, PDF EN/AR, Arabic RTL, mobile, quota
python users.py     # register, History, server restart, isolation, password reset, delete, guest limit
python ai.py        # AI available, AI outage mid-session, AI-mode PDF, re-run without AI
python a11y.py      # axe-core WCAG 2.1 A/AA scan of every screen
```
Screenshots and generated PDFs are written next to the scripts (`shots/`, `*.pdf`).
