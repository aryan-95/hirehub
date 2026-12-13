#!/usr/bin/env bash
# One-time cluster setup: namespace, metrics-server (for HPA), AWS Load Balancer Controller (for Ingress -> ALB),
# and cluster access for the GitHub deploy role. Needs: aws, eksctl, kubectl, helm. Idempotent.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=config.sh
source ./config.sh
LBC_POLICY_VERSION="v3.7.1"                       # tag of aws-load-balancer-controller whose IAM policy we use
LBC_CHART_VERSION="${LBC_CHART_VERSION:-}"        # optional: pin the helm chart version once it works for you

echo "==> namespace"
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

echo "==> metrics-server (needed by the HPAs)"
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

echo "==> AWS Load Balancer Controller"
POLICY_ARN="arn:aws:iam::${ACCOUNT_ID}:policy/AWSLoadBalancerControllerIAMPolicy"
if ! aws iam get-policy --policy-arn "$POLICY_ARN" >/dev/null 2>&1; then
  curl -fsSL -o /tmp/lbc_iam_policy.json \
    "https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/${LBC_POLICY_VERSION}/docs/install/iam_policy.json"
  aws iam create-policy --policy-name AWSLoadBalancerControllerIAMPolicy --policy-document file:///tmp/lbc_iam_policy.json >/dev/null
fi
eksctl create iamserviceaccount --cluster "$CLUSTER" --region "$AWS_REGION" --namespace kube-system \
  --name aws-load-balancer-controller --attach-policy-arn "$POLICY_ARN" --override-existing-serviceaccounts --approve
VPC_ID="$(aws eks describe-cluster --name "$CLUSTER" --region "$AWS_REGION" --query cluster.resourcesVpcConfig.vpcId --output text)"
helm repo add eks https://aws.github.io/eks-charts >/dev/null 2>&1 || true
helm repo update >/dev/null
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller -n kube-system \
  ${LBC_CHART_VERSION:+--version "$LBC_CHART_VERSION"} \
  --set clusterName="$CLUSTER" --set region="$AWS_REGION" --set vpcId="$VPC_ID" \
  --set serviceAccount.create=false --set serviceAccount.name=aws-load-balancer-controller
kubectl -n kube-system rollout status deployment/aws-load-balancer-controller --timeout=180s

echo "==> EKS access entry for the GitHub deploy role (edit rights in namespace '$NAMESPACE' only)"
DEPLOY_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${DEPLOY_ROLE_NAME}"
aws eks create-access-entry --cluster-name "$CLUSTER" --region "$AWS_REGION" --principal-arn "$DEPLOY_ROLE_ARN" --type STANDARD >/dev/null 2>&1 || echo "   (access entry already exists)"
aws eks associate-access-policy --cluster-name "$CLUSTER" --region "$AWS_REGION" --principal-arn "$DEPLOY_ROLE_ARN" \
  --policy-arn arn:aws:eks::aws:cluster-access-policy/AmazonEKSEditPolicy \
  --access-scope "type=namespace,namespaces=${NAMESPACE}" >/dev/null
echo "Done."
