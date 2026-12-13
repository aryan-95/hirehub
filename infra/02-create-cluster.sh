#!/usr/bin/env bash
# Creates the EKS cluster (takes ~15-20 minutes). Needs: aws cli v2, eksctl, kubectl.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=config.sh
source ./config.sh
eksctl create cluster -f cluster.yaml
aws eks update-kubeconfig --name "$CLUSTER" --region "$AWS_REGION"
kubectl get nodes -o wide
