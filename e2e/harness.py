"""Shared harness: starts the real backend + real frontend dev server, drives headless Chrome, records results."""
import os, re, signal, socket, subprocess, sys, tempfile, time, json, urllib.request
E2E = os.path.dirname(os.path.abspath(__file__)); BACKEND = os.path.join(E2E, "..", "backend"); FRONTEND = os.path.join(E2E, "..", "frontend"); SHOTS = os.path.join(E2E, "shots"); os.makedirs(SHOTS, exist_ok=True)
CHROME = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}     # default: Playwright's own Chromium
API = "http://localhost:8000"; WEB = "http://localhost:5173"

class Stack:
    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="basrar_e2e_"); self.procs = {}
        self.env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "OPENROUTER_API_KEY")}      # no AI keys: AI is genuinely unavailable
        self.env.update({"PYTHONPATH": BACKEND, "BASRAR_ENV": "development", "JWT_SECRET": "e2e-secret-" + "z" * 40, "DATABASE_URL": f"sqlite:///{self.tmp}/e2e.db",
                         "SESSION_STORE_DIR": f"{self.tmp}/sessions", "CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173"})
        self.logs = {"api": f"{self.tmp}/api.log", "web": f"{self.tmp}/web.log"}
    def _wait(self, url, secs=60):
        t = time.time()
        while time.time() - t < secs:
            try: urllib.request.urlopen(url, timeout=2); return True
            except Exception: time.sleep(0.5)
        raise RuntimeError(f"timeout waiting for {url}\n" + open(self.logs["api"]).read()[-1500:])
    def start_api(self, target="app.main:app"):
        self.env["PYTHONPATH"] = BACKEND + os.pathsep + E2E
        self.procs["api"] = subprocess.Popen([sys.executable, "-m", "uvicorn", target, "--port", "8000", "--log-level", "info"], cwd=BACKEND, env=self.env, stdout=open(self.logs["api"], "a"), stderr=subprocess.STDOUT)
        self._wait(API + "/health")
    def start_web(self):
        env = {**self.env, "VITE_API_URL": API}
        self.procs["web"] = subprocess.Popen(["npx", "vite", "--port", "5173", "--strictPort", "--host", "localhost"], cwd=FRONTEND, env=env, stdout=open(self.logs["web"], "a"), stderr=subprocess.STDOUT)
        self._wait(WEB)
    def stop_api(self):
        p = self.procs.pop("api", None)
        if p: p.terminate(); p.wait(timeout=15)
    def stop(self):
        for n in list(self.procs): 
            p = self.procs.pop(n); p.terminate()
            try: p.wait(timeout=15)
            except Exception: p.kill()
    def api_log(self): return open(self.logs["api"]).read()

RESULTS = []
def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail)); print(("PASS " if ok else "FAIL ") + name + (f"  -> {detail}" if detail and not ok else (f"  ({detail})" if detail else "")), flush=True)
