"""Event bus on Redis Streams (swap for SQS/SNS/EventBridge in the cloud phase)."""
import json
import logging

from redis.exceptions import RedisError

from .redis_client import get_redis

log = logging.getLogger("events")
STREAM = "hirehub:events"


def publish(event_type: str, payload: dict) -> bool:
    r = get_redis()
    if not r:
        return False
    try:
        r.xadd(STREAM, {"type": event_type, "data": json.dumps(payload)}, maxlen=10000, approximate=True)
        return True
    except RedisError as exc:
        log.warning("failed to publish %s: %s", event_type, exc)
        return False
