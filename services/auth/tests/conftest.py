import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"

import fakeredis
import pytest
from fastapi.testclient import TestClient

from hirehub import redis_client
from hirehub.db import Base, engine
from hirehub.security import create_token


@pytest.fixture()
def fake_redis():
    r = fakeredis.FakeRedis(decode_responses=True)
    redis_client._client = r
    return r


@pytest.fixture()
def client(fake_redis):
    from app.main import app
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c


def auth_header(user_id=1, role="recruiter", email="r@x.com", name="Rita Recruiter"):
    return {"Authorization": f"Bearer {create_token(user_id, email, role, name)}"}
