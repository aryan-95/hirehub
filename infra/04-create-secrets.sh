#!/usr/bin/env bash
# Creates the app secrets in the cluster (random values, never committed to git). Safe to re-run: skips if present.
# Later you will replace this with External Secrets Operator + AWS Secrets Manager.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=config.sh
source ./config.sh
if kubectl -n "$NAMESPACE" get secret hirehub-secrets >/dev/null 2>&1; then echo "secrets already exist - nothing to do"; exit 0; fi
PG_PASS="$(openssl rand -hex 16)"
JWT="$(openssl rand -hex 32)"
kubectl -n "$NAMESPACE" create secret generic postgres-secret --from-literal=POSTGRES_PASSWORD="$PG_PASS"
kubectl -n "$NAMESPACE" create secret generic hirehub-secrets \
  --from-literal=JWT_SECRET="$JWT" \
  --from-literal=DATABASE_URL="postgresql+psycopg://hirehub:${PG_PASS}@postgres:5432/hirehub"
echo "secrets created"
