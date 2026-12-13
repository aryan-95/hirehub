# CI/CD and deployment to EKS - runbook

```
 git push main ─► GitHub Actions ─┬─ test (4 services)     ─┐
                                  ├─ lint (hadolint, kubeconform)
                                  └─ build x5 ─ Trivy scan ─ push :<git-sha> ─► ECR
                                                                         │
                          (OIDC, no AWS keys)                            ▼
                                  deploy.yml ─► migrate Jobs ─► kubectl apply -k ─► rollout ─► smoke test ─► (auto rollback on failure)
                                                                    │
                                                  EKS (2 AZ, private nodes) ◄── ALB (AWS Load Balancer Controller)
```

## 0. Prerequisites
- AWS account with an admin user for the one-time bootstrap (**set an AWS Budget alert first** - see costs below)
- CLI tools: `aws` (v2), `eksctl`, `kubectl`, `helm`, `gh` (GitHub CLI), `git`
- `aws configure` done, and `aws sts get-caller-identity` works

## 1. Put the code on GitHub
```bash
cd hirehub
git init -b main && git add -A && git commit -m "HireHub"
gh repo create hirehub --private --source=. --push     # note your OWNER/REPO, e.g. aryan/hirehub
```
(The first CI run starts now and will fail at the ECR push - that is expected until step 2 is done.)

## 2. AWS bootstrap: ECR + GitHub OIDC + IAM roles (2 minutes)
```bash
GITHUB_REPO=OWNER/REPO ./infra/01-bootstrap-aws.sh
```
It creates 5 ECR repos (scan-on-push, keep last 20 images), the GitHub OIDC provider, and two roles:

| Role | Who can assume it | Can do |
|---|---|---|
| `hirehub-gha-ecr` | only `main` branch of your repo | push images to `hirehub/*` |
| `hirehub-gha-deploy` | only the GitHub environment `dev` of your repo | `eks:DescribeCluster`, read ECR; in-cluster rights are namespace-scoped (step 4) |

Run the four `gh variable set ...` commands it prints. **No AWS keys are stored in GitHub.**

## 3. Create the EKS cluster (15-20 min)
```bash
./infra/02-create-cluster.sh
```
2 AZs, private managed node group (2x t3.medium), single NAT, OIDC enabled, EBS CSI driver.
`kubectl get nodes` should show 2 Ready nodes. (If you change the cluster name, change it in `infra/cluster.yaml` too.)

## 4. Cluster add-ons and access
```bash
./infra/03-cluster-addons.sh     # namespace, metrics-server, AWS Load Balancer Controller, deploy-role access
./infra/04-create-secrets.sh     # random JWT secret + DB password, created in-cluster only
```
The deploy role gets the `AmazonEKSEditPolicy` access policy **scoped to namespace `hirehub`** (EKS access entries,
no `aws-auth` ConfigMap editing).

## 5. Ship it
```bash
git commit --allow-empty -m "first deploy" && git push        # or re-run the latest workflow in the Actions tab
```
Watch **Actions -> ci**: test -> lint -> build/scan/push -> deploy. The deploy job prints the ALB URL in its summary.
The first deploy takes a few extra minutes while AWS provisions the load balancer.

## 6. Verify
```bash
kubectl -n hirehub get pods,svc,ingress,hpa
ALB=$(kubectl -n hirehub get ingress hirehub -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'); echo http://$ALB
python3 scripts/seed.py http://$ALB            # demo jobs + logins
curl -s http://$ALB/api/jobs | head -c 300
kubectl -n hirehub logs deploy/applications --tail=5          # structured JSON logs
kubectl -n hirehub port-forward svc/notifications 8000:80 &   # then: curl localhost:8000/internal/notifications/recent
```
Open the URL, log in, apply to a job, and refresh: the footer shows **which pod** served each service.

## 7. Demo the platform features (screenshot these for the resume)
| Demo | How |
|---|---|
| Autoscaling | `docker run --rm -i grafana/k6 run -e BASE=http://$ALB - < scripts/loadtest.js` and in another terminal `kubectl -n hirehub get hpa -w` |
| Self-healing | `kubectl -n hirehub delete pod -l app.kubernetes.io/name=jobs` while browsing - no errors (2 replicas, PDB, preStop drain) |
| Zero-downtime release | change something, push, watch `kubectl -n hirehub rollout status deploy/jobs` |
| Rollback | Actions -> **deploy** -> Run workflow -> paste an older commit SHA (it verifies the images exist first) |
| Failure handling | break `/ready` on purpose: the rollout stalls, the pipeline fails, and the rollback step restores the previous revision |

## 8. Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | The OIDC `sub` claim must match exactly (case-sensitive): `repo:OWNER/REPO:ref:refs/heads/main` for push, `...:environment:dev` for deploy. Re-run step 2 with the right `GITHUB_REPO` |
| Deploy job: `You must be logged in to the server (Unauthorized)` | Access entry missing - re-run `03-cluster-addons.sh`; confirm cluster name in the GitHub variable `EKS_CLUSTER` |
| Pods `ImagePullBackOff` | Tag not in ECR (check the ci build job) or wrong account/region in the images block |
| Ingress has no ADDRESS | `kubectl -n kube-system logs deploy/aws-load-balancer-controller` (usually IAM policy or subnet tags) |
| Pods `Pending` | Node capacity: `kubectl describe pod`. t3.medium nodes hold ~17 pods each; scale the node group or lower HPA max |
| `postgres-0` Pending | EBS CSI driver not ready: `kubectl -n kube-system get pods \| grep ebs` |
| Trivy fails the build | A fixable HIGH/CRITICAL CVE in a dependency or base image: bump it. Accepted risks go in a `.trivyignore` with a comment |
| App `503` right after first deploy | Migration Jobs still running: `kubectl -n hirehub get jobs` |

## 9. Costs - and how not to get a surprise bill
Roughly (ap-south-1, check current AWS pricing): EKS control plane ~$0.10/h, 2x t3.medium, NAT gateway, ALB and EBS
together are on the order of **$5-7 per day** while the cluster exists. Create an AWS Budget alert (e.g. $15) first.
**Tear down after each demo session:** `./infra/teardown.sh` (deletes the Ingress first so the ALB is removed, then the cluster).
Re-creating takes ~20 minutes and everything is scripted, which is itself a good thing to show.

## 10. What this stage proves (and the honest limits)
You can truthfully say: keyless CI/CD (GitHub OIDC), per-service build matrix, image vulnerability scanning gate,
ECR with lifecycle policies, EKS with managed private nodes, ALB ingress, HPA/PDB/probes/rolling updates, DB migrations as
Jobs, one-click rollback, namespace-scoped deploy permissions.
Not yet (next phases in `DEVOPS_ROADMAP.md`): Terraform instead of CLI scripts, RDS/ElastiCache instead of in-cluster
data stores, Secrets Manager + External Secrets, HTTPS/ACM + a domain, Argo CD GitOps, Prometheus/Grafana, image signing.
