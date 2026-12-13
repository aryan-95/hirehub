# shellcheck shell=bash
# Shared settings for all infra scripts. Override by exporting variables before running.
export AWS_REGION="${AWS_REGION:-ap-south-1}"
export CLUSTER="${CLUSTER:-hirehub-dev}"
export NAMESPACE="${NAMESPACE:-hirehub}"
export GITHUB_REPO="${GITHUB_REPO:-}"            # owner/repo  e.g. aryan/hirehub  (required by 01-bootstrap-aws.sh)
export ECR_ROLE_NAME="hirehub-gha-ecr"
export DEPLOY_ROLE_NAME="hirehub-gha-deploy"
SERVICES="auth jobs applications notifications frontend"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export ACCOUNT_ID SERVICES
