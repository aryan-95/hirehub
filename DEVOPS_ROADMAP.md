# DevOps roadmap - turning HireHub into a resume-grade platform project

Goal: show the skills hiring managers expect from a DevOps / Platform / Cloud engineer with **2-3 years**
of experience. The application is done; everything below is *your* platform work. Order = suggested build order.
Each phase ends with something demonstrable and a measurable resume line - **only claim what you actually build
and can explain in an interview, and fill in real numbers from your own measurements.**

## Phase 1 - CI with supply-chain security (GitHub Actions)
> **Status: started** - `.github/workflows/ci.yml` has tests, lint, Trivy gate, OIDC push to ECR. Still to add: Syft SBOM, cosign signing, path filters.
- Matrix build/test/push for the 4 services + frontend (path-filtered so only changed services build)
- Push to ECR tagged with git SHA (never `latest`)
- **AWS auth via GitHub OIDC -> IAM role (no long-lived access keys)**
- Trivy image scan (fail on HIGH/CRITICAL), Hadolint, SBOM (Syft), image signing (cosign)
- Resume line: *"CI pipeline builds, tests, scans and signs N images per commit in X min using OIDC (zero static credentials)"*

## Phase 2 - Infrastructure as Code (Terraform)
- Modules: `vpc`, `eks`, `rds-postgres`, `elasticache-redis`, `ecr`, `iam-irsa`, `acm/route53`
- Remote state (S3 + locking), separate `dev` / `prod` via tfvars, `terraform fmt/validate`, tflint, checkov in CI
- Infracost comment on every PR
- Use **RDS + ElastiCache**, not in-cluster Postgres/Redis, for the "real" environment

## Phase 3 - Kubernetes deployment (EKS)
> **Status: started** - `k8s/` (Kustomize), `infra/` scripts and `docs/CICD_AND_EKS.md` deploy it with probes, HPA, PDB, migration Jobs and an ALB. Still to add: Helm or more overlays, External Secrets, IRSA for SES, NetworkPolicies.
- Helm chart (or Kustomize overlays) for all services; probes -> `/health` & `/ready`; requests/limits
- HPA on CPU (and on a custom metric later), PodDisruptionBudgets, topology spread across AZs
- Migration Job (`python -m app.migrate`, `AUTO_MIGRATE=false`)
- **External Secrets Operator** pulling `JWT_SECRET` + DB creds from AWS Secrets Manager
- **IRSA**: notifications pod gets SES permission only; NetworkPolicies (only `applications` -> `jobs`)
- AWS Load Balancer Controller Ingress with the routing table from the README; ACM TLS

## Phase 4 - GitOps & progressive delivery
- Argo CD (app-of-apps); CI only bumps the image tag in the manifests repo
- Argo Rollouts canary for `jobs` / `applications` with automated analysis on the 5xx rate and p95 latency
  (metrics already exposed) and auto-rollback
- Resume line: *"GitOps delivery with canary + automatic rollback driven by Prometheus SLO metrics"*

## Phase 5 - Observability & SLOs
- kube-prometheus-stack + ServiceMonitors (the `/metrics` endpoints are ready), Grafana RED dashboards per service
- JSON logs -> Loki or CloudWatch Logs Insights, query by `request_id`
- Alerts: error ratio, p95 latency, `notifications_stream_pending`, pod restarts; define 2 SLOs with error budgets
- Stretch: OpenTelemetry tracing (request IDs are already propagated), Container Insights

## Phase 6 - Reliability proof
- **k6 load test** -> show HPA scaling in Grafana (UI footer shows pods changing)
- Chaos checks you can *demo*: kill a pod (zero failed requests), stop Redis (app stays up, `x-cache` disappears,
  notifications pause then drain), drain a node
- RDS automated backups + a documented restore drill; short runbooks for 3 alerts

## Phase 7 - Cost & security hardening (differentiators)
- Karpenter / spot for non-prod, scheduled scale-down of dev (ties into your CloudWise FinOps project), cost allocation tags
- Kyverno or Pod Security `restricted`, Trivy Operator, WAF on the ALB, least-privilege IAM review (Access Analyzer)

## Optional app extensions that create *cloud* work
- Resume upload via **S3 pre-signed URLs** + virus scan Lambda
- Replace Redis Streams with **SQS/SNS (or EventBridge)** + DLQ
- AI resume-to-job matching (fits your GenAI background) as a separate service behind its own HPA

## What a strong README/portfolio page for this project shows
Architecture diagram - CI/CD diagram - a Grafana screenshot during a load test - the Terraform module tree -
cost per month for dev - a "failure drill" write-up. Evidence beats buzzwords.




(.venv) aryan@ubuntu:~/hirehub/terraform/eks$ terraform output vpc_id
"vpc-0f50fcefda15eda76"
(.venv) aryan@ubuntu:~/hirehub/terraform/eks$ terraform output public_subnet_ids
[
  "subnet-0c765f57837d5b220",
  "subnet-0afa85742d69ac0c1",
]
(.venv) aryan@ubuntu:~/hirehub/terraform/eks$ echo 'module.eks.node_security_group_id' | terraform console
"sg-08ed18ec8f9b2cae5"
(.venv) aryan@ubuntu:~/hirehub/terraform/eks$ aws ec2 describe-subnets \
  --region ap-south-1 \
  --filters "Name=vpc-id,Values=vpc-0f50fcefda15eda76" \
  --query 'Subnets[].[SubnetId,CidrBlock,AvailabilityZone]' \
  --output table
------------------------------------------------------------
|                      DescribeSubnets                     |
+--------------------------+---------------+---------------+
|  subnet-0afa85742d69ac0c1|  10.0.2.0/24  |  ap-south-1b  |
|  subnet-0c765f57837d5b220|  10.0.1.0/24  |  ap-south-1a  |
+--------------------------+---------------+---------------+
(.venv) aryan@ubuntu:~/hirehub/terraform/eks$ 