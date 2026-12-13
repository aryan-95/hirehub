from conftest import auth_header

JOB = {"title": "DevOps Engineer", "company": "Acme", "location": "Bengaluru", "job_type": "full-time",
       "remote": True, "salary_min": 100, "salary_max": 200, "skills": ["AWS", "aws", " Terraform "],
       "description": "Run our EKS platform and CI/CD pipelines."}


def post(client, uid=1, **over):
    return client.post("/api/jobs", json={**JOB, **over}, headers=auth_header(uid))


def test_create_requires_recruiter(client):
    assert client.post("/api/jobs", json=JOB).status_code == 401
    assert client.post("/api/jobs", json=JOB, headers=auth_header(2, role="candidate")).status_code == 403
    r = post(client)
    assert r.status_code == 201 and r.json()["skills"] == ["AWS", "Terraform"]


def test_validation(client):
    assert post(client, salary_min=500, salary_max=100).status_code == 422
    assert post(client, description="too short").status_code == 422
    assert post(client, job_type="slave").status_code == 422


def test_search_filters_and_pagination(client):
    post(client, title="DevOps Engineer", location="Bengaluru", remote=True)
    post(client, title="Backend Developer", company="Globex", location="Pune", remote=False, job_type="contract")
    post(client, title="Data Analyst", location="Delhi", remote=False, job_type="internship")
    assert client.get("/api/jobs").json()["total"] == 3
    assert client.get("/api/jobs?q=backend").json()["items"][0]["company"] == "Globex"
    assert client.get("/api/jobs?location=pune").json()["total"] == 1
    assert client.get("/api/jobs?job_type=internship").json()["total"] == 1
    assert client.get("/api/jobs?remote=true").json()["total"] == 1
    page = client.get("/api/jobs?page=2&page_size=2").json()
    assert len(page["items"]) == 1 and page["total"] == 3
    assert client.get("/api/jobs?page_size=500").status_code == 422


def test_cache_hit_and_invalidation(client):
    post(client)
    assert client.get("/api/jobs").headers["x-cache"] == "MISS"
    assert client.get("/api/jobs").headers["x-cache"] == "HIT"
    post(client, title="Another Job Title")
    r = client.get("/api/jobs")
    assert r.headers["x-cache"] == "MISS" and r.json()["total"] == 2  # cache invalidated on write


def test_ownership_rules_and_close(client):
    jid = post(client, uid=1).json()["id"]
    assert client.put(f"/api/jobs/{jid}", json=JOB, headers=auth_header(2)).status_code == 403
    assert client.delete(f"/api/jobs/{jid}", headers=auth_header(2)).status_code == 403
    assert client.put(f"/api/jobs/{jid}", json={**JOB, "title": "Senior DevOps"}, headers=auth_header(1)).json()["title"] == "Senior DevOps"
    assert client.delete(f"/api/jobs/{jid}", headers=auth_header(1)).json()["status"] == "closed"
    assert client.get("/api/jobs").json()["total"] == 0           # closed jobs are not listed
    assert client.get(f"/api/jobs/{jid}").json()["status"] == "closed"
    assert len(client.get("/api/jobs/mine", headers=auth_header(1)).json()) == 1
    assert client.get("/api/jobs/mine", headers=auth_header(2)).json() == []


def test_not_found_and_internal_route(client):
    assert client.get("/api/jobs/999").status_code == 404
    jid = post(client).json()["id"]
    internal = client.get(f"/internal/jobs/{jid}").json()
    assert internal["recruiter_email"] == "r@x.com"
    assert "recruiter_email" not in client.get(f"/api/jobs/{jid}").json()   # not leaked publicly


def test_works_without_redis(client, fake_redis):
    from hirehub import redis_client
    redis_client._client = None  # simulate no Redis configured
    post(client)
    r = client.get("/api/jobs")
    assert r.status_code == 200 and r.json()["total"] == 1
