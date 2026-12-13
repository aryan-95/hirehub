import json
import logging
import socket
import threading
import time

from prometheus_client import Counter, Gauge
from redis.exceptions import RedisError, ResponseError

from hirehub.events import STREAM
from hirehub.redis_client import get_redis

from .emailer import Backend
from .handlers import render

log = logging.getLogger("consumer")
GROUP = "notifications"
CONSUMER = socket.gethostname()
RECENT_KEY = "hirehub:notifications:recent"

SENT = Counter("notifications_sent_total", "Notifications sent", ["event_type", "backend"])
FAILED = Counter("notifications_failed_total", "Notification failures", ["event_type"])
LAG = Gauge("notifications_stream_pending", "Messages delivered but not yet acked")


def ensure_group(r) -> None:
    try:
        r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise


def process(r, backend: Backend, msg_id: str, fields: dict) -> None:
    """Handle one message. Acks on success and on poison messages; leaves it pending on send failure."""
    etype = fields.get("type", "unknown")
    try:
        data = json.loads(fields["data"])
        messages = render(etype, data)
    except (KeyError, ValueError):
        log.error("dropping malformed event", extra={"msg_id": msg_id, "event_type": etype})
        r.xack(STREAM, GROUP, msg_id)
        return
    try:
        for to, subject, body in messages:
            backend.send(to, subject, body)
            r.lpush(RECENT_KEY, json.dumps({"to": to, "subject": subject, "type": etype, "at": time.time()}))
            r.ltrim(RECENT_KEY, 0, 49)
            SENT.labels(etype, backend.name).inc()
    except Exception:
        FAILED.labels(etype).inc()
        log.exception("send failed, will retry", extra={"msg_id": msg_id, "event_type": etype})
        return
    r.xack(STREAM, GROUP, msg_id)


def run(backend: Backend, stop: threading.Event, block_ms: int = 2000, reclaim_idle_ms: int = 60000) -> None:
    last_reclaim = 0.0
    while not stop.is_set():
        r = get_redis()
        if not r:
            time.sleep(2)
            continue
        try:
            ensure_group(r)
            # take over messages left pending by crashed pods
            if time.time() - last_reclaim > 30:
                last_reclaim = time.time()
                _, claimed, *_ = r.xautoclaim(STREAM, GROUP, CONSUMER, min_idle_time=reclaim_idle_ms, count=20)
                for msg_id, fields in claimed:
                    process(r, backend, msg_id, fields)
            res = r.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=10, block=block_ms)
            for _, entries in res or []:
                for msg_id, fields in entries:
                    process(r, backend, msg_id, fields)
            LAG.set(r.xpending(STREAM, GROUP)["pending"])
        except RedisError as exc:
            log.warning("redis error in consumer loop: %s", exc)
            time.sleep(2)
