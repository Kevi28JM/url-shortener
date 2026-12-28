import os
import secrets
import string
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse, RedirectResponse
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, HttpUrl

from prometheus_client import Counter
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/shortener"
)
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7

pool = ConnectionPool(DATABASE_URL, open=False, min_size=1, max_size=10)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 3600  # seconds

# Short timeouts and no retries, so a dead Redis doesn't slow the app much
cache = Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_timeout=0.2,
    socket_connect_timeout=0.2,
    retry=Retry(NoBackoff(), 0),
)
CACHE_LOOKUPS = Counter("cache_lookups_total", "Cache lookups", ["result"])

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: open the DB pool and make sure the table exists
    pool.open(wait=True, timeout=30)
    with pool.connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                code       TEXT PRIMARY KEY,
                url        TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
    yield
    # Shutdown
    pool.close()


app = FastAPI(title="URL Shortener", lifespan=lifespan)

# Adds http_requests_total, http_request_duration_seconds etc. and serves /metrics
# Registered BEFORE /{code} so "/metrics" isn't mistaken for a short code.
Instrumentator().instrument(app).expose(app, include_in_schema=False)


class ShortenRequest(BaseModel):
    url: HttpUrl


class ShortenResponse(BaseModel):
    code: str
    short_url: str


def generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


@app.get("/health", response_class=PlainTextResponse)
def health():
    return "ok"


@app.post("/shorten", response_model=ShortenResponse, status_code=201)
def shorten(body: ShortenRequest):
    url = str(body.url)
    for _ in range(5):  # retry in the (very unlikely) case of a code collision
        code = generate_code()
        try:
            with pool.connection() as conn:
                conn.execute(
                    "INSERT INTO links (code, url) VALUES (%s, %s)", (code, url)
                )
            return ShortenResponse(code=code, short_url=f"{BASE_URL}/{code}")
        except UniqueViolation:
            continue
    raise HTTPException(status_code=500, detail="Could not generate a unique code")


@app.get("/{code}")
def redirect(code: str):
    try:
        url = cache.get(code)
        CACHE_LOOKUPS.labels("hit" if url else "miss").inc()
    except RedisError:
        url = None
        CACHE_LOOKUPS.labels("error").inc()

    if url is None:
        with pool.connection() as conn:
            row = conn.execute("SELECT url FROM links WHERE code = %s", (code,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Short link not found")
        url = row[0]
        try:
            cache.set(code, url, ex=CACHE_TTL)
        except RedisError:
            pass

    return RedirectResponse(url=url, status_code=302)