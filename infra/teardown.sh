#!/usr/bin/env bash
# Deletes everything that costs money. ORDER MATTERS: remove the Ingress first so the controller deletes the ALB,
# otherwise the ALB/security groups block VPC deletion and keep billing.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=config.sh
source ./config.sh
read -r -p "Delete cluster $CLUSTER and all its data in $AWS_REGION? type 'yes': " ans; [ "$ans" = "yes" ] || exit 1
kubectl -n "$NAMESPACE" delete ingress --all --ignore-not-found --wait=true || true
sleep 45                                            # give the controller time to remove the ALB
kubectl delete namespace "$NAMESPACE" --ignore-not-found --wait=true || true   # also releases the EBS volume
helm uninstall aws-load-balancer-controller -n kube-system || true
eksctl delete cluster -f cluster.yaml --wait
echo "Cluster deleted. ECR repos / IAM roles are free to keep (ECR storage is cents). Check the console for leftover ALBs/volumes."
