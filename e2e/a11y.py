import json, re, sys, time
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from harness import *
from harness import CHROME
from playwright.sync_api import sync_playwright, expect
AXE = open(os.environ.get("AXE_JS", os.path.join(HERE, "node_modules", "axe-core", "axe.min.js")), encoding="utf-8").read()
stack = Stack(); stack.start_api(); stack.start_web(); found = {}
def scan(pg, name):
    time.sleep(1.4)
    pg.evaluate(AXE); r = pg.evaluate("axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}})")
    v = [x for x in r["violations"]]; found[name] = v
    print(f"== {name}: {len(v)} violation types")
    for x in v:
        print(f"   [{x['impact']}] {x['id']}: ({len(x['nodes'])} nodes)")
        if x["id"] == "color-contrast":
            pairs = {}
            for n in x["nodes"]:
                d = n["any"][0]["data"]; k = (d.get("fgColor"), d.get("bgColor"), d.get("contrastRatio"), d.get("fontSize"))
                pairs.setdefault(k, []).append(re.sub(r"\s+", " ", n["html"])[:60])
            for k, ex in pairs.items(): print(f"      fg={k[0]} bg={k[1]} ratio={k[2]} size={k[3]} x{len(ex)}  e.g. {ex[0]!r}")
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, **CHROME, args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.goto(WEB + "/"); expect(pg.get_by_text("Guest: 3 analyses")).to_be_visible(timeout=10000); scan(pg, "login (EN)")
    pg.get_by_role("button", name=re.compile("Don't have an account")).click(); scan(pg, "sign-up")
    pg.get_by_role("button", name=re.compile("العربية|^English$")).click(); scan(pg, "login (AR, RTL)"); pg.get_by_role("button", name=re.compile("العربية|^English$")).click()
    pg.get_by_role("button", name=re.compile("Continue without signing in")).click(); pg.wait_for_url("**/upload"); expect(pg.get_by_text("Guest session")).to_be_visible(timeout=8000); scan(pg, "upload")
    pg.locator("input[type=file]").set_input_files(os.path.join(HERE, "sales.csv")); expect(pg.get_by_text("Data preview")).to_be_visible(timeout=20000); scan(pg, "upload + preview")
    pg.get_by_role("button", name=re.compile("Run AI analysis")).click(); pg.wait_for_url("**/dashboard"); expect(pg.get_by_text("Your approval is needed")).to_be_visible(timeout=60000); scan(pg, "approvals")
    for _ in range(3):
        if pg.get_by_text("Your approval is needed").count():
            pg.get_by_role("button", name="Approve all").click(); pg.get_by_role("button", name=re.compile("Apply decisions")).click(); time.sleep(2)
    expect(pg.get_by_text("Total Sales").first).to_be_visible(timeout=60000); time.sleep(1); scan(pg, "dashboard")
    pg.set_viewport_size({"width": 390, "height": 844}); time.sleep(0.5); scan(pg, "dashboard (mobile)")
    b.close()
stack.stop(); json.dump({k: [{"id": x["id"], "impact": x["impact"], "n": len(x["nodes"])} for x in v] for k, v in found.items()}, open(os.path.join(HERE, "a11y.json"), "w"))
