import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.agent import persistence
from app.agent import router as agent_router
from app.api import auth, datasets
from app.core import settings
from app.core.database import init_schema

log = logging.getLogger("basrar")


def _purge_loop():
    while True:
        try:
            n = persistence.purge_expired()
            if n: log.info("retention: removed %s expired analyses", n)
        except Exception as e:                                   # a failed purge must never take the server down
            log.warning("retention purge failed: %s", e)
        time.sleep(3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_schema()                                             # creates missing tables only; existing tables are never altered
    except Exception as e:
        if settings.IS_PROD:
            raise                                                 # a production deploy without a working database must fail loudly
        log.error("Database unavailable (%s). Analysis and guest access still work; sign-in and registration will not.", type(e).__name__)
    threading.Thread(target=_purge_loop, daemon=True, name="retention").start()
    yield


app = FastAPI(title="Basrar AI Data Analytics Platform", version="2.0.0", lifespan=lifespan,
              docs_url=None if settings.IS_PROD else "/docs", redoc_url=None, openapi_url=None if settings.IS_PROD else "/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,          # explicit origins only: a wildcard together with credentials is unsafe
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Cache-Control", "no-store")      # analysis data must not be cached by browsers or proxies
    if settings.IS_PROD: resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


app.include_router(auth.router)
app.include_router(datasets.router)
app.include_router(agent_router.router)


@app.get("/")
def root():
    return {"message": "Welcome to Basrar API - System is fully running!"}


@app.get("/health")
def health():
    return {"status": "ok", "env": settings.ENV, "guest_enabled": settings.GUEST_ENABLED}
