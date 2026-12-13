import json
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.exceptions import RedisError

from hirehub.config import settings
from hirehub.observability import setup_observability
from hirehub.redis_client import get_redis, redis_ready

from . import consumer
from .emailer import get_backend

settings.service_name = "notifications"
_stop = threading.Event()
_thread: threading.Thread | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _thread
    _stop.clear()
    _thread = threading.Thread(target=consumer.run, args=(get_backend(), _stop), daemon=True, name="consumer")
    _thread.start()
    yield
    _stop.set()
    _thread.join(timeout=5)


app = FastAPI(title="HireHub Notifications Worker", lifespan=lifespan)
setup_observability(app, {"redis": redis_ready, "consumer": lambda: bool(_thread and _thread.is_alive())})


# Internal only (not routed by the Ingress). Handy in demos: kubectl port-forward svc/notifications 8000
@app.get("/internal/notifications/recent", tags=["internal"])
def recent():
    r = get_redis()
    try:
        return [json.loads(x) for x in (r.lrange(consumer.RECENT_KEY, 0, 19) if r else [])]
    except RedisError:
        return []
