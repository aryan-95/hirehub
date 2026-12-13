import pytest
from conftest import auth_header
from hirehub.events import STREAM

JOB = {"id": 7, "title": "SRE", "company": "Acme", "status": "open", "recruiter_id": 1, "recruiter_email": "r@x.com"}
CAND = dict(role="candidate", email="c@x.com", name="Cara Candidate")


@pytest.fixture(autouse=True)
def fake_jobs(monkeypatch):
    jobs = {7: dict(JOB), 8: {**JOB, "id": 8, "status": "closed"}}
    monkeypatch.setattr("app.main.fetch_job", lambda jid: jobs.get(jid))
    return jobs


def apply(client, uid=10, job_id=7, **over):
    return client.post("/api/applications", json={"job_id": job_id, "cover_letter": "hire me"},
                       headers=auth_header(uid, **{**CAND, **over}))


def test_apply_flow_and_event(client, fake_redis):
    r = apply(client)
    assert r.status_code == 201 and r.json()["status"] == "applied" and r.json()["job_title"] == "SRE"
    events = fake_redis.xrange(STREAM)
    assert len(events) == 1 and events[0][1]["type"] == "application.created"


def test_rules(client):
    assert client.post("/api/applications", json={"job_id": 7}).status_code == 401
    assert client.post("/api/applications", json={"job_id": 7}, headers=auth_header(1)).status_code == 403  # recruiter
    assert apply(client, job_id=999).status_code == 404
    assert apply(client, job_id=8).status_code == 409                    # closed
    assert apply(client).status_code == 201
    assert apply(client).status_code == 409                              # duplicate
    assert apply(client, uid=11, email="d@x.com").status_code == 201     # other candidate ok


def test_candidate_sees_only_own(client):
    apply(client, uid=10)
    apply(client, uid=11, email="d@x.com")
    mine = client.get("/api/applications/mine", headers=auth_header(10, **CAND)).json()
    assert len(mine) == 1 and mine[0]["candidate_email"] == "c@x.com"
    assert client.get("/api/applications/mine", headers=auth_header(1)).status_code == 403


def test_recruiter_view_status_and_stats(client, fake_redis):
    aid = apply(client).json()["id"]
    apply(client, uid=11, email="d@x.com")
    rec = auth_header(1)
    assert len(client.get("/api/applications/job/7", headers=rec).json()) == 2
    assert client.get("/api/applications/job/7", headers=auth_header(2)).json() == []   # other recruiter sees nothing

    r = client.patch(f"/api/applications/{aid}/status", json={"status": "interview"}, headers=rec)
    assert r.status_code == 200 and r.json()["status"] == "interview"
    assert client.patch(f"/api/applications/{aid}/status", json={"status": "bogus"}, headers=rec).status_code == 422
    assert client.patch(f"/api/applications/{aid}/status", json={"status": "offered"}, headers=auth_header(2)).status_code == 404
    assert client.patch(f"/api/applications/{aid}/status", json={"status": "offered"}, headers=auth_header(10, **CAND)).status_code == 403

    s = client.get("/api/applications/stats", headers=rec).json()
    assert s["total"] == 2 and s["by_status"]["interview"] == 1 and s["by_status"]["applied"] == 1 and s["by_job"] == {"7": 2}
    types = [e[1]["type"] for e in fake_redis.xrange(STREAM)]
    assert types.count("application.status_changed") == 1


def test_same_status_does_not_emit_event(client, fake_redis):
    aid = apply(client).json()["id"]
    client.patch(f"/api/applications/{aid}/status", json={"status": "applied"}, headers=auth_header(1))
    assert len(fake_redis.xrange(STREAM)) == 1
