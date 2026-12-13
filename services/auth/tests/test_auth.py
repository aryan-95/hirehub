from conftest import auth_header

REG = {"email": "Ann@Example.com", "password": "supersecret", "full_name": "Ann Lee", "role": "candidate"}


def test_register_login_me(client):
    r = client.post("/api/auth/register", json=REG)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "ann@example.com" and body["user"]["role"] == "candidate"
    assert "password" not in str(body)

    r = client.post("/api/auth/login", json={"email": "ann@example.com", "password": "supersecret"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["full_name"] == "Ann Lee"


def test_duplicate_email_conflict(client):
    client.post("/api/auth/register", json=REG)
    assert client.post("/api/auth/register", json=REG).status_code == 409


def test_bad_password_and_unknown_user(client):
    client.post("/api/auth/register", json=REG)
    assert client.post("/api/auth/login", json={"email": "ann@example.com", "password": "wrongwrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "whatever1"}).status_code == 401


def test_validation(client):
    assert client.post("/api/auth/register", json={**REG, "password": "short"}).status_code == 422
    assert client.post("/api/auth/register", json={**REG, "role": "admin"}).status_code == 422
    assert client.post("/api/auth/register", json={**REG, "email": "not-an-email"}).status_code == 422


def test_me_requires_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_login_rate_limit(client):
    for _ in range(10):
        client.post("/api/auth/login", json={"email": "a@b.com", "password": "xxxxxxxx"})
    assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "xxxxxxxx"}).status_code == 429


def test_health_ready_metrics(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").status_code == 200
    client.post("/api/auth/register", json=REG)
    m = client.get("/metrics").text
    assert 'http_requests_total{method="POST",path="/api/auth/register"' in m
    assert "users_registered_total" in m
    assert client.get("/health").headers["x-served-by"].startswith("auth/")
