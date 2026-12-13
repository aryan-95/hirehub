#!/usr/bin/env bash
# Creates: 5 ECR repos, GitHub OIDC provider, 2 least-privilege IAM roles (push images / deploy to EKS).
# Idempotent - safe to re-run.   Usage:  GITHUB_REPO=owner/repo ./infra/01-bootstrap-aws.sh
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=config.sh
source ./config.sh
: "${GITHUB_REPO:?set GITHUB_REPO=owner/repo}"
OIDC_HOST="token.actions.githubusercontent.com"
OIDC_ARN="arn:aws:iam::${ACCOUNT_ID}:oidc-provider/${OIDC_HOST}"

echo "==> ECR repositories"
for s in $SERVICES; do
  aws ecr describe-repositories --repository-names "hirehub/$s" --region "$AWS_REGION" >/dev/null 2>&1 || \
    aws ecr create-repository --repository-name "hirehub/$s" --region "$AWS_REGION" \
      --image-scanning-configuration scanOnPush=true --encryption-configuration encryptionType=AES256 >/dev/null
  aws ecr put-lifecycle-policy --repository-name "hirehub/$s" --region "$AWS_REGION" --lifecycle-policy-text '{
    "rules":[{"rulePriority":1,"description":"keep last 20 images","selection":{"tagStatus":"any","countType":"imageCountMoreThan","countNumber":20},"action":{"type":"expire"}}]}' >/dev/null
  echo "   hirehub/$s"
done

echo "==> GitHub OIDC provider"
if aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$OIDC_ARN" >/dev/null 2>&1; then
  echo "   exists"
else
  aws iam create-open-id-connect-provider --url "https://${OIDC_HOST}" --client-id-list sts.amazonaws.com \
    --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 >/dev/null
  echo "   created"
fi

trust() { # $1 = allowed token "sub" claim
  cat <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"${OIDC_ARN}"},
"Action":"sts:AssumeRoleWithWebIdentity",
"Condition":{"StringEquals":{"${OIDC_HOST}:aud":"sts.amazonaws.com","${OIDC_HOST}:sub":"$1"}}}]}
JSON
}
upsert_role() { # $1 name, $2 trust-json
  if aws iam get-role --role-name "$1" >/dev/null 2>&1; then
    aws iam update-assume-role-policy --role-name "$1" --policy-document "$2"
  else
    aws iam create-role --role-name "$1" --assume-role-policy-document "$2" --max-session-duration 3600 >/dev/null
  fi
}

echo "==> Role $ECR_ROLE_NAME (push images; only the main branch of $GITHUB_REPO can assume it)"
upsert_role "$ECR_ROLE_NAME" "$(trust "repo:${GITHUB_REPO}:ref:refs/heads/main")"
aws iam put-role-policy --role-name "$ECR_ROLE_NAME" --policy-name ecr-push --policy-document "{
 \"Version\":\"2012-10-17\",\"Statement\":[
  {\"Effect\":\"Allow\",\"Action\":\"ecr:GetAuthorizationToken\",\"Resource\":\"*\"},
  {\"Effect\":\"Allow\",\"Action\":[\"ecr:BatchCheckLayerAvailability\",\"ecr:BatchGetImage\",\"ecr:GetDownloadUrlForLayer\",
    \"ecr:InitiateLayerUpload\",\"ecr:UploadLayerPart\",\"ecr:CompleteLayerUpload\",\"ecr:PutImage\",\"ecr:DescribeImages\"],
   \"Resource\":\"arn:aws:ecr:${AWS_REGION}:${ACCOUNT_ID}:repository/hirehub/*\"}]}"

echo "==> Role $DEPLOY_ROLE_NAME (deploy; only the GitHub 'dev' environment of $GITHUB_REPO can assume it)"
upsert_role "$DEPLOY_ROLE_NAME" "$(trust "repo:${GITHUB_REPO}:environment:dev")"
aws iam put-role-policy --role-name "$DEPLOY_ROLE_NAME" --policy-name eks-deploy --policy-document "{
 \"Version\":\"2012-10-17\",\"Statement\":[
  {\"Effect\":\"Allow\",\"Action\":\"eks:DescribeCluster\",\"Resource\":\"arn:aws:eks:${AWS_REGION}:${ACCOUNT_ID}:cluster/${CLUSTER}\"},
  {\"Effect\":\"Allow\",\"Action\":\"ecr:DescribeImages\",\"Resource\":\"arn:aws:ecr:${AWS_REGION}:${ACCOUNT_ID}:repository/hirehub/*\"}]}"

cat <<MSG

Done. Add these as GitHub repository VARIABLES (Settings -> Secrets and variables -> Actions -> Variables).
They are not secrets - no AWS keys are stored anywhere:

  gh variable set AWS_REGION          --body "${AWS_REGION}"
  gh variable set AWS_ECR_ROLE_ARN    --body "arn:aws:iam::${ACCOUNT_ID}:role/${ECR_ROLE_NAME}"
  gh variable set AWS_DEPLOY_ROLE_ARN --body "arn:aws:iam::${ACCOUNT_ID}:role/${DEPLOY_ROLE_NAME}"
  gh variable set EKS_CLUSTER         --body "${CLUSTER}"

MSG
