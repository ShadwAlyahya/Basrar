import json, re, sys, time, urllib.request, urllib.error
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from harness import *
from harness import CHROME
from playwright.sync_api import sync_playwright, expect
from app.tests.test_api_flow import sales_csv

df, raw = sales_csv(n=300, dups=6, missing=5, seed=21); CSV = os.path.join(HERE, "users.csv"); open(CSV, "wb").write(raw)
stack = Stack(); stack.start_api(); stack.start_web(); errors = []

def shot(page, n): page.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
def step(name, fn, page=None):
    try: r = fn(); record(name, True, r if isinstance(r, str) else "")
    except Exception as e:
        record(name, False, " | ".join(str(e).splitlines()[:4])[:420])
        if page:
            try: shot(page, "FAIL_" + re.sub(r"\W+", "_", name)[:50])
            except Exception: pass
def code_from_log(kind):
    time.sleep(0.6); m = re.findall(rf"{kind} code is: (\d{{6}})", stack.api_log()); assert m, f"no {kind} code in server log"; return m[-1]
def api(tok, path, method="GET", body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, method=method, headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try: r = urllib.request.urlopen(req, timeout=15); return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None

def signup(page, name, email, pw):
    page.goto(WEB + "/"); page.get_by_role("button", name=re.compile("Don't have an account")).click()
    page.get_by_label("Full Name").fill(name); page.get_by_label("Email Address").fill(email); page.get_by_label("Password", exact=True).fill(pw)
    page.get_by_role("button", name=re.compile("Sign Up & Send Code")).click(); expect(page.get_by_text("Verify Your Email")).to_be_visible(timeout=15000)
    page.get_by_label("Verification Code").fill(code_from_log("verification")); page.get_by_role("button", name=re.compile("Verify Code & Enter")).click(); page.wait_for_url("**/upload", timeout=15000)

def analyse(page, path):
    page.locator("input[type=file]").set_input_files(path); expect(page.get_by_text("Data preview")).to_be_visible(timeout=20000)
    page.get_by_role("button", name=re.compile("Run AI analysis")).click(); page.wait_for_url("**/dashboard", timeout=15000)
    for _ in range(4):
        try: expect(page.get_by_text("Your approval is needed")).to_be_visible(timeout=45000 if _ == 0 else 6000)
        except Exception: break
        page.get_by_role("button", name="Approve all").click(); page.get_by_role("button", name=re.compile("Apply decisions")).click(); time.sleep(1.5)
    expect(page.get_by_text("Total Sales").first).to_be_visible(timeout=60000)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, **CHROME, args=["--no-sandbox"])
    c1 = b.new_context(viewport={"width": 1366, "height": 900}); pg = c1.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)[:200])); pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)

    step("U1 register with e-mailed code -> signed in as a real user", lambda: (signup(pg, "Layla Test", "layla@example.com", "Passw0rdX1"),
         expect(pg.get_by_text("Hello, Layla Test")).to_be_visible(), expect(pg.get_by_role("button", name="History", exact=True)).to_be_visible(),
         expect(pg.get_by_text(re.compile("saved for 90 days"))).to_be_visible(timeout=8000)), pg)
    step("U2 analysis as a registered user", lambda: analyse(pg, CSV), pg)
    sid = pg.evaluate("localStorage.getItem('basrar_session')"); tok1 = pg.evaluate("localStorage.getItem('token')")
    kpi_total = lambda: re.search(r"Total Sales\s*([\d,\.]+)", pg.inner_text("body")).group(1)
    shown = kpi_total() if sid else None

    def u3():
        pg.goto(WEB + "/upload"); pg.get_by_role("button", name="History", exact=True).click()
        expect(pg.get_by_text("users.csv")).to_be_visible(timeout=10000); expect(pg.get_by_text("Analyses are kept for 90 days")).to_be_visible()
        shot(pg, "10_history"); pg.get_by_text("users.csv").first.click(); pg.wait_for_url("**/dashboard", timeout=10000)
        expect(pg.get_by_text("Total Sales").first).to_be_visible(timeout=30000); assert kpi_total() == shown
    step("U3 History lists the analysis; reopening shows the same numbers", u3, pg)

    def u4():
        stack.stop_api(); time.sleep(1); stack.start_api()                       # a complete server restart
        pg.reload(); expect(pg.get_by_text("Total Sales").first).to_be_visible(timeout=40000)
        assert kpi_total() == shown, (kpi_total(), shown)
        status, d = api(tok1, f"/agent/sessions/{sid}/dashboard"); assert status == 200 and d["provenance"]["original_sha256"]
        assert len(d["audit"]) >= 2
    step("U4 full server restart: signed-in user, session and results all restored", u4, pg)

    def u5():
        c2 = b.new_context(); p2 = c2.new_page(); signup(p2, "Omar Other", "omar@example.com", "Passw0rdX2")
        tok2 = p2.evaluate("localStorage.getItem('token')")
        for path in (f"/agent/sessions/{sid}/dashboard", f"/agent/sessions/{sid}/report?lang=EN", f"/agent/sessions/{sid}/cleaned.csv"): assert api(tok2, path)[0] == 404, path
        assert api(tok2, f"/agent/sessions/{sid}", "DELETE")[0] in (404, 405)
        assert api(tok2, "/agent/history")[1] == []
        p2.goto(WEB + "/dashboard", wait_until="load"); p2.evaluate(f"localStorage.setItem('basrar_session','{sid}')"); p2.reload()
        expect(p2.get_by_text(re.compile("expired|No active analysis"))).to_be_visible(timeout=15000)
        assert "Total Sales" not in p2.inner_text("body"), "another user's data leaked into the page"
        c2.close()
    step("U5 data isolation: a second user cannot read, export or delete the first user's analysis", u5)

    def u6():
        pg.goto(WEB + "/upload"); pg.get_by_role("button", name=re.compile("Sign Out")).click(); pg.wait_for_url(WEB + "/")
        assert pg.evaluate("localStorage.getItem('token')") is None
        pg.get_by_role("button", name="Forgot Password?").click(); pg.get_by_label("Email Address").fill("layla@example.com"); pg.get_by_role("button", name="Send Reset Code").click()
        expect(pg.get_by_text("Reset Your Password")).to_be_visible(timeout=10000)
        pg.get_by_label("Verification Code").fill(code_from_log("reset")); pg.get_by_label("New Password").fill("BrandNewPw77"); pg.get_by_role("button", name="Set New Password").click()
        expect(pg.get_by_text("Password updated")).to_be_visible(timeout=10000)
        pg.get_by_label("Email Address").fill("layla@example.com"); pg.get_by_label("Password", exact=True).fill("Passw0rdX1"); pg.get_by_role("button", name="Sign In").click()
        expect(pg.get_by_text("Incorrect email or password")).to_be_visible(timeout=10000)                  # the OLD password no longer works
        pg.get_by_label("Password", exact=True).fill("BrandNewPw77"); pg.get_by_role("button", name="Sign In").click(); pg.wait_for_url("**/upload", timeout=10000)
    step("U6 password reset completed through the UI (old password rejected, new one works)", u6, pg)

    def u7():
        pg.get_by_role("button", name="History", exact=True).click(); expect(pg.get_by_text("users.csv")).to_be_visible(timeout=10000)
        pg.get_by_role("button", name=re.compile("Delete users.csv")).click(); pg.get_by_role("button", name="Delete", exact=True).click()
        expect(pg.get_by_text(re.compile("No previous analyses"))).to_be_visible(timeout=10000)
        assert api(tok1, f"/agent/sessions/{sid}/dashboard")[0] in (404, 401)
        import os; assert not os.path.exists(f"{stack.tmp}/sessions/{sid}"), "files must be removed from disk"
    step("U7 manual delete removes the analysis and its files", u7, pg)

    def u8():
        c3 = b.new_context(viewport={"width": 1366, "height": 900}); g = c3.new_page(); g.goto(WEB + "/")
        g.get_by_role("button", name=re.compile("Continue without signing in")).click(); g.wait_for_url("**/upload", timeout=10000)
        tok = g.evaluate("localStorage.getItem('token')")
        import io, urllib.request as U
        for _ in range(3):
            body = b"--X\r\nContent-Disposition: form-data; name=\"file\"; filename=\"g.csv\"\r\nContent-Type: text/csv\r\n\r\n" + raw + b"\r\n--X--\r\n"
            r = U.urlopen(U.Request(API + "/agent/sessions", data=body, method="POST", headers={"Authorization": "Bearer " + tok, "Content-Type": "multipart/form-data; boundary=X"}), timeout=20); assert r.status == 200
        g.reload(); expect(g.get_by_text(re.compile("Guest session: 3 of 3"))).to_be_visible(timeout=10000)
        g.locator("input[type=file]").set_input_files(CSV)
        expect(g.get_by_text(re.compile("used all guest analyses|Guest accounts can run 3 analyses"))).to_be_visible(timeout=10000); shot(g, "11_guest_limit")
        c3.close()
    step("U8 guest limit (3 analyses) enforced and explained", u8)
    json.dump(errors, open(os.path.join(HERE, "console_users.json"), "w")); c1.close(); b.close()
stack.stop()
print("\nSUMMARY:", sum(1 for r in RESULTS if r[1]), "passed,", sum(1 for r in RESULTS if not r[1]), "failed; console errors:", len(errors)); [print("  ", e) for e in errors[:6]]
