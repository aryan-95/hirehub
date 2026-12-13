import json
import threading
import time

from hirehub.events import STREAM, publish
from app import consumer
from app.emailer import LogBackend
from app.handlers import render

CREATED = {"application_id": 1, "job_title": "SRE", "company": "Acme", "candidate_name": "Cara",
           "candidate_email": "c@x.com", "recruiter_email": "r@x.com"}


class Recorder(LogBackend):
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject))


def test_render():
    msgs = render("application.created", CREATED)
    assert [m[0] for m in msgs] == ["c@x.com", "r@x.com"]
    assert render("application.status_changed", {**CREATED, "status": "offered"})[0][2].count("OFFERED") == 1
    assert render("something.else", {}) == []


def test_consumer_processes_acks_and_survives_poison(fake_redis):
    consumer.ensure_group(fake_redis)
    publish("application.created", CREATED)
    fake_redis.xadd(STREAM, {"type": "application.created", "data": "{not json"})   # poison
    rec = Recorder()
    for _, entries in fake_redis.xreadgroup(consumer.GROUP, "t1", {STREAM: ">"}, count=10):
        for mid, fields in entries:
            consumer.process(fake_redis, rec, mid, fields)
    assert rec.sent == [("c@x.com", "Application received: SRE at Acme"), ("r@x.com", "New applicant for SRE")]
    assert fake_redis.xpending(STREAM, consumer.GROUP)["pending"] == 0
    assert len(fake_redis.lrange(consumer.RECENT_KEY, 0, -1)) == 2


def test_failed_send_stays_pending(fake_redis):
    class Boom(LogBackend):
        def send(self, *a):
            raise RuntimeError("smtp down")
    consumer.ensure_group(fake_redis)
    publish("application.created", CREATED)
    for _, entries in fake_redis.xreadgroup(consumer.GROUP, "t1", {STREAM: ">"}, count=10):
        for mid, fields in entries:
            consumer.process(fake_redis, Boom(), mid, fields)
    assert fake_redis.xpending(STREAM, consumer.GROUP)["pending"] == 1   # will be retried / reclaimed


def test_background_loop_end_to_end(client, fake_redis):
    # `client` starts the app lifespan, which starts the consumer thread (LogBackend)
    publish("application.created", CREATED)
    deadline = time.time() + 8
    while time.time() < deadline and not fake_redis.llen(consumer.RECENT_KEY):
        time.sleep(0.2)
    assert fake_redis.llen(consumer.RECENT_KEY) == 2
    assert len(client.get("/internal/notifications/recent").json()) == 2
    assert client.get("/ready").status_code == 200
