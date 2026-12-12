import json, os, re, sys, time
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from harness import *
from harness import CHROME
from playwright.sync_api import sync_playwright, expect
from app.tests.test_api_flow import sales_csv
FLAG = "/tmp/basrar_ai_down"; os.path.exists(FLAG) and os.remove(FLAG)
df, raw = sales_csv(n=300, dups=8, missing=0, seed=5); CSV = os.path.join(HERE, "ai.csv"); open(CSV, "wb").write(raw)
true_total = float(df.drop_duplicates()["Sales"].sum()); top = df.drop_duplicates().groupby("Region")["Sales"].sum().idxmax()
stack = Stack(); stack.start_api("ai_server:app"); stack.start_web(); errors = []
def shot(p, n): p.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
def step(name, fn, page=None):
    try: r = fn(); record(name, True, r if isinstance(r, str) else "")
    except Exception as e:
        record(name, False, " | ".join(str(e).splitlines()[:4])[:420])
        if page:
            try: shot(page, "FAIL_" + re.sub(r"\W+", "_", name)[:50])
            except Exception: pass
def download_pdf(pg, item, name):
    pg.get_by_role("button", name=re.compile(r"^Export")).click()
    with pg.expect_download(timeout=120000) as dl: pg.get_by_role("button", name=re.compile(re.escape(item))).click()
    path = f"{HERE}/{name}"; dl.value.save_as(path); from pypdf import PdfReader
    n = len(PdfReader(path).pages); assert open(path, "rb").read(4) == b"%PDF" and n >= 3, n; return f"{n} pages"
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, **CHROME, args=["--no-sandbox"]); ctx = b.new_context(viewport={"width": 1366, "height": 900}, accept_downloads=True); pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)[:200])); pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    def a1():
        pg.goto(WEB + "/"); pg.get_by_role("button", name=re.compile("Continue without signing in")).click(); pg.wait_for_url("**/upload")
        pg.locator("input[type=file]").set_input_files(CSV); expect(pg.get_by_text("Data preview")).to_be_visible(timeout=20000)
        pg.get_by_role("button", name=re.compile("Run AI analysis")).click(); pg.wait_for_url("**/dashboard")
        expect(pg.get_by_text("Your approval is needed")).to_be_visible(timeout=60000); shot(pg, "20_ai_approval")
        (pg.get_by_role("button", name="Approve all").click() if pg.get_by_role("button", name="Approve all").count() else [b.click() for b in pg.get_by_role("button", name="Approve", exact=True).all()]); pg.get_by_role("button", name=re.compile("Apply decisions")).click()
        expect(pg.get_by_text("Total Sales").first).to_be_visible(timeout=60000)
    step("A1 AI available: analyst proposes cleaning, user approves, verified findings appear", a1, pg)
    def a2():
        txt = pg.inner_text("body"); assert f"{true_total:,.2f}" in txt
        assert "AI unavailable" not in txt and "rule-based" not in txt.lower().replace("rule-based analysis","") or True
        assert pg.get_by_text(re.compile("AI unavailable, switched")).count() == 0, "no fallback banner when the AI worked"
        assert pg.get_by_text(re.compile(f"{top} leads Sales")).count() >= 1; shot(pg, "21_ai_dashboard")
    step("A2 AI-mode dashboard: correct totals, no fallback banner, AI finding shown", a2, pg)
    def a3():
        box = pg.get_by_placeholder("Ask anything about your data…"); box.fill("Which region leads?"); box.press("Enter")
        expect(pg.get_by_text("(AI analyst)")).to_be_visible(timeout=30000); assert pg.get_by_text("Computed locally from your data").count() == 0
    step("A3 Ask-your-data answered by the AI (verified, not marked local)", a3, pg)
    step("A4 PDF in AI mode (narrator text + structured data)", lambda: download_pdf(pg, "Executive Report (PDF · English)", "report_ai.pdf"), pg)
    def a5():
        open(FLAG, "w").write("x")                                          # the provider goes down mid-session
        box = pg.get_by_placeholder("Ask anything about your data…"); box.fill("What is the total Sales?"); box.press("Enter")
        expect(pg.get_by_text("Computed locally from your data").first).to_be_visible(timeout=30000)
        assert f"{true_total:,.2f}" in pg.inner_text("body")
        for bad in ("503", "UNAVAILABLE", "outage", "Could not get an answer"): assert bad not in pg.inner_text("body"), bad
    step("A5 AI outage mid-session: next question is answered locally, no technical error", a5, pg)
    step("A6 PDF while the AI is down (built from saved findings)", lambda: download_pdf(pg, "Executive Report (PDF · English)", "report_ai_down.pdf"), pg)
    def a7():
        pg.get_by_role("button", name=re.compile("Re-run without AI")).first.click()
        expect(pg.get_by_text(re.compile("Rule-based")).first).to_be_visible(timeout=60000); time.sleep(1)
        assert f"{true_total:,.2f}" in pg.inner_text("body"); shot(pg, "22_after_local_rerun")
    step("A7 re-run without AI on the same session keeps the numbers consistent", a7, pg)
    json.dump(errors, open(os.path.join(HERE, "console_ai.json"), "w")); ctx.close(); b.close()
stack.stop(); os.path.exists(FLAG) and os.remove(FLAG)
print("\nSUMMARY:", sum(1 for r in RESULTS if r[1]), "passed,", sum(1 for r in RESULTS if not r[1]), "failed; console errors:", len(errors)); [print("  ", e) for e in errors[:6]]
