"""Run as a Kubernetes init Job:  python -m app.migrate"""
from hirehub.db import init_db
from . import models  # noqa: F401  (register tables)

if __name__ == "__main__":
    init_db()
    print("migrations applied")
