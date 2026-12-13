SERVICES := auth jobs applications notifications

.PHONY: up down logs seed test venv
up:      ## run the full stack locally
	docker compose up --build -d
down:
	docker compose down -v
logs:
	docker compose logs -f --tail=50
seed:    ## load demo jobs + users
	python3 scripts/seed.py http://localhost:8080
venv:
	python3 -m venv .venv && .venv/bin/pip install -q -r services/shared/requirements.txt httpx==0.28.1 boto3==1.35.90 pytest fakeredis
test:    ## unit/API tests for every service (needs `make venv` first)
	@for s in $(SERVICES); do echo "== $$s"; (cd services/$$s && PYTHONPATH=../shared:. ../../.venv/bin/python -m pytest -q -p no:cacheprovider tests) || exit 1; done
