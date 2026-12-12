import json, os, re, sys, time
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from harness import *
from harness import CHROME
from playwright.sync_api import sync_playwright, expect
import numpy as np, pandas as pd
from app.tests.test_api_flow import sales_csv

df, raw = sales_csv(n=420, dups=10, missing=8, seed=11)
CSV = os.path.join(HERE, "sales.csv"); open(CSV, "wb").write(raw)
true_total = float(df.drop_duplicates()["Sales"].sum())          # what the dashboard must show after the duplicates are removed
stack = Stack(); stack.start_api(); stack.start_web()
console_errors = []

def shot(page, name): page.screenshot(path=f"{SHOTS}/{name}.png", full_page=True)
def step(name, fn, page=None):
    try: r = fn(); record(name, True, r if isinstance(r, str) else "")
    except Exception as e:
        record(name, False, " | ".join(str(e).splitlines()[:4])[:420])
        if page: 
            try: shot(page, "FAIL_" + re.sub(r"\W+", "_", name)[:50])
            except Exception: pass

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, **CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1366, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.on("console", lambda m: console_errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append("PAGEERROR " + str(e)[:200]))
    runs = []
    page.on("request", lambda r: runs.append((r.method, r.url, r.post_data)) if "/run" in r.url and r.method == "POST" else None)

    # ---------------------------------------------------------------- unauthenticated + guest
    def s1():
        page.goto(WEB + "/upload"); page.wait_for_url(WEB + "/", timeout=8000); expect(page.get_by_text("Welcome to Basrar")).to_be_visible()
    step("S1 protected route redirects to sign-in", s1, page)
    def s2():
        expect(page.get_by_text("Guest: 3 analyses")).to_be_visible(timeout=8000)            # limits come from the server
        page.get_by_role("button", name=re.compile("Continue without signing in")).click(); page.wait_for_url("**/upload", timeout=10000)
        expect(page.get_by_text("Hi, Guest Analyst!")).to_be_visible()
        assert page.get_by_role("button", name="History", exact=True).count() == 0, "guests have no history button"
        expect(page.get_by_text(re.compile("Guest session: 0 of 3"))).to_be_visible(timeout=8000)
    step("S2 guest mode: real session, real limits, no history", s2, page)

    # ---------------------------------------------------------------- upload -> approvals -> dashboard (AI unavailable)
    def s3():
        page.locator("input[type=file]").set_input_files(CSV); expect(page.get_by_text("Data preview")).to_be_visible(timeout=20000)
        page.get_by_role("button", name=re.compile("Run AI analysis")).click(); page.wait_for_url("**/dashboard", timeout=15000)
        expect(page.get_by_text("Your approval is needed")).to_be_visible(timeout=60000)
        shot(page, "03_approvals")
        page.get_by_role("button", name="Approve all").click(); page.get_by_role("button", name=re.compile("Apply decisions")).click()
        for _ in range(3):
            try: expect(page.get_by_text("Basrar Analytics Dashboard").first).to_be_visible(timeout=3000)
            except Exception: pass
            if page.get_by_text("Your approval is needed").count():
                page.get_by_role("button", name="Approve all").click(); page.get_by_role("button", name=re.compile("Apply decisions")).click()
            else: break
        expect(page.get_by_text("Total Sales").first).to_be_visible(timeout=60000)
    step("S3 default objective + approvals -> analysis completes without AI", s3, page)
    def s3b():
        expect(page.get_by_text(re.compile("AI unavailable, switched to rule-based"))).to_be_visible()
        txt = page.inner_text("body")
        assert f"{true_total:,.2f}" in txt, f"dashboard total {true_total:,.2f} not shown"
        for bad in ("Traceback", "429", "RESOURCE_EXHAUSTED", "undefined", "[object Object]", "NaN"): assert bad not in txt, f"'{bad}' visible on page"
    step("S3b numbers on screen equal the raw data; no technical errors visible", s3b, page)
    def s3c():
        rows = page.locator("table").first.inner_text()
        assert "Before cleaning" in page.inner_text("body") and "After cleaning" in page.inner_text("body")
        n0, n1 = len(df), len(df.drop_duplicates())
        assert f"{n0}" in rows and f"{n1}" in rows, rows
        shot(page, "04_dashboard_top"); page.screenshot(path=f"{SHOTS}/04b_viewport.png", clip={"x":0,"y":0,"width":1366,"height":900}); page.evaluate("window.scrollTo(0, 900)"); page.screenshot(path=f"{SHOTS}/04c_viewport2.png"); page.evaluate("window.scrollTo(0,0)")
    step("S3c data-quality before/after table shows real extracted values", s3c, page)
    def s3d():
        titles = [t.strip().lower() for t in page.locator("h4").all_inner_texts() if t.strip()]
        chart_titles = [t for t in titles if "by " in t or "over time" in t or "distribution" in t or "forecast" in t or "margin" in t]
        assert len(chart_titles) == len(set(chart_titles)) and len(chart_titles) >= 3, chart_titles
        assert page.locator(".recharts-wrapper").count() == len(chart_titles), f"{page.locator('.recharts-wrapper').count()} charts vs {len(chart_titles)} titles"
        return f"{len(chart_titles)} unique charts"
    step("S3d every chart appears exactly once", s3d, page)
    def s3e():
        body = page.inner_text("body")
        assert "High-confidence findings" in body and "Suggested next step" in body
        assert "Limitations" in body or "Exploratory" in body or "limitations" in body
        shot(page, "05_insights")
    step("S3e insights grouped by confidence with interpretation/action", s3e, page)

    # ---------------------------------------------------------------- reload: reopening must not re-run anything
    def s4():
        n_before = len(runs); page.reload(); expect(page.get_by_text("Total Sales").first).to_be_visible(timeout=30000); time.sleep(1.5)
        new = runs[n_before:]
        assert all('"rerun":true' not in (x[2] or "").replace(" ", "") for x in new), f"reload re-ran analysis: {new}"
        expect(page.get_by_text(f"{true_total:,.2f}").first).to_be_visible()
    step("S4 reload restores the analysis without a new run", s4, page)

    # ---------------------------------------------------------------- Ask your data (AI down -> computed locally)
    def s5():
        top = df.drop_duplicates().groupby("Region")["Sales"].sum().idxmax()
        box = page.get_by_placeholder("Ask anything about your data…"); box.fill("Which region has the highest Sales?"); box.press("Enter")
        expect(page.get_by_text("Computed locally from your data").first).to_be_visible(timeout=30000)
        txt = page.inner_text("body"); assert top in txt
        for bad in ("Could not get an answer", "unavailable right now", "LLM unavailable", "429"): assert bad not in txt, bad
        expect(page.get_by_text("Numbers verified").first).to_be_visible()
        shot(page, "06_chat")
    step("S5 Ask-your-data answers locally, verified, with sources", s5, page)
    def s5b():
        page.reload(); expect(page.get_by_text("Which region has the highest Sales?")).to_be_visible(timeout=30000)
    step("S5b conversation is restored after reload", s5b, page)

    # ---------------------------------------------------------------- PDF
    def pdf(label, menu_text, fname):
        page.get_by_role("button", name=re.compile(r"^Export")).click()
        with page.expect_download(timeout=120000) as dl: page.get_by_role("button", name=re.compile(re.escape(menu_text))).click()
        path = f"{HERE}/{fname}"; dl.value.save_as(path)
        data = open(path, "rb").read(); assert data[:4] == b"%PDF" and len(data) > 30000, len(data)
        from pypdf import PdfReader
        pages = len(PdfReader(path).pages); assert pages >= 3, pages
        return f"{pages} pages, {len(data)//1024} KB"
    step("S6 PDF (English, offline mode) downloads", lambda: pdf("en", "Executive Report (PDF · English)", "report_en.pdf"), page)
    step("S6b PDF (Arabic, offline mode) downloads", lambda: pdf("ar", "Executive Report (PDF · Arabic)", "report_ar.pdf"), page)

    # ---------------------------------------------------------------- Arabic UI + mobile
    def s7():
        page.get_by_role("button", name=re.compile("العربية|^English$")).click()
        page.wait_for_load_state(); time.sleep(1)
        expect(page.get_by_text("لوحة تحليلات بصرار").first).to_be_visible(timeout=20000)
        assert page.evaluate("getComputedStyle(document.querySelector('div[style*=direction]')).direction") == "rtl"
        shot(page, "07_arabic")
    step("S7 Arabic dashboard (RTL)", s7, page)
    def s8():
        page.set_viewport_size({"width": 390, "height": 844}); time.sleep(1)
        w = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"); shot(page, "08_mobile")
        assert w[0] <= w[1] + 2, f"horizontal overflow on mobile: {w}"
        page.set_viewport_size({"width": 1366, "height": 900})
    step("S8 mobile viewport: no horizontal overflow", s8, page)
    page.evaluate("localStorage.setItem('basrar_lang','EN')")

    # ---------------------------------------------------------------- guest limits through the UI
    def s9():
        tok = page.evaluate("localStorage.getItem('token')")
        import urllib.request as U
        r = lambda path, method="GET", **k: U.urlopen(U.Request(API + path, headers={"Authorization": "Bearer " + tok}, method=method), timeout=10)
        lim = json.load(r("/agent/limits")); assert lim["analyses_used"] == 1 and lim["analyses_allowed"] == 3, lim
    step("S9 guest quota is counted server-side", s9, page)

    json.dump({"console_errors": console_errors}, open(os.path.join(HERE, "console.json"), "w"))
    ctx.close(); b.close()

stack.stop()
print("\nSUMMARY:", sum(1 for r in RESULTS if r[1]), "passed,", sum(1 for r in RESULTS if not r[1]), "failed")
print("console errors:", len(console_errors)); [print("  ", e) for e in console_errors[:8]]
