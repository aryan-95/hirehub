"""Redis helpers. Every helper degrades gracefully if Redis is down or unset."""
import json
import logging

import redis
from redis.exceptions import RedisError

from .config import settings

log = logging.getLogger("redis")
_client: "redis.Redis | None" = None


def get_redis():
    global _client
    if _client is None and settings.redis_url:
        _client = redis.Redis.from_url(
            settings.redis_url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2
        )
    return _client


def redis_ready() -> bool:
    r = get_redis()
    return bool(r and r.ping())


def cache_get(key: str):
    r = get_redis()
    if not r:
        return None
    try:
        raw = r.get(key)
        return json.loads(raw) if raw else None
    except RedisError:
        return None


def cache_set(key: str, value, ttl: int = 30) -> None:
    r = get_redis()
    if r:
        try:
            r.setex(key, ttl, json.dumps(value, default=str))
        except RedisError:
            pass


def cache_version(ns: str) -> str:
    r = get_redis()
    try:
        return (r.get(f"ver:{ns}") if r else None) or "0"
    except RedisError:
        return "0"


def cache_bump(ns: str) -> None:
    r = get_redis()
    if r:
        try:
            r.incr(f"ver:{ns}")
        except RedisError:
            pass


def rate_limit(key: str, limit: int, window: int) -> bool:
    """Fixed-window limiter. Returns True if the request is allowed."""
    r = get_redis()
    if not r:
        return True
    try:
        n = r.incr(key)
        if n == 1:
            r.expire(key, window)
        return n <= limit
    except RedisError:
        return True
