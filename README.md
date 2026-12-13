# HireHub — Microservices Hiring Platform

HireHub is a job-hiring platform built as a microservices application and a practical cloud and DevOps project. Candidates can discover jobs and submit applications; recruiters can publish jobs and manage applicants through a hiring pipeline.

The project brings together a frontend, four backend services, PostgreSQL, Redis, Docker, Terraform, Amazon ECR, and Amazon EKS. The deployment roadmap includes Kubernetes ingress and CI/CD.

> **Documentation status:** This README combines the available earlier project snapshot with the current deployment discussion. Your working project may have changed since the snapshot. Check your current `docker-compose.yml`, Dockerfiles, application code, and Terraform plan before following version-specific details. AWS resource state is not assumed: always check your own account.

## Contents

- [Project overview](#project-overview)
- [Architecture](#architecture)
- [Services](#services)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Local development](#local-development)
- [Configuration](#configuration)
- [API endpoints](#api-endpoints)
- [AWS deployment overview](#aws-deployment-overview)
- [Terraform state and AWS checks](#terraform-state-and-aws-checks)
- [ECR setup](#ecr-setup)
- [Build and push images](#build-and-push-images)
- [EKS setup](#eks-setup)
- [Kubernetes deployment roadmap](#kubernetes-deployment-roadmap)
- [CI/CD roadmap](#cicd-roadmap)
- [Troubleshooting](#troubleshooting)
- [Cleanup and cost management](#cleanup-and-cost-management)
- [Security and limitations](#security-and-limitations)

## Project overview

HireHub models a typical hiring workflow:

1. A recruiter creates and manages job postings.
2. A candidate searches for a role and applies.
3. A recruiter reviews applications and updates their status.
4. Application events are sent through Redis for the notifications worker.

The project is also a learning environment for containerization, cloud infrastructure, Kubernetes, and deployment automation.

## Architecture

HireHub follows a microservices-based architecture. Candidates and recruiters use the frontend, which is served by Nginx. Nginx routes requests to the appropriate backend service. PostgreSQL stores persistent application data, while Redis supports caching, rate limiting, and event communication for notifications.

### Application Architecture

The diagram below shows the main application components and their interactions.

```mermaid
flowchart TB
    U["Users<br/>Candidate / Recruiter"]

    subgraph APP["HireHub Application"]
        FE["Frontend<br/>HTML, CSS, JavaScript"]
        NX["Nginx<br/>Web Server / Reverse Proxy"]

        subgraph SERVICES["Backend Microservices"]
            AUTH["Authentication Service<br/>Python + FastAPI"]
            JOBS["Jobs Service<br/>Python + FastAPI"]
            APPS["Applications Service<br/>Python + FastAPI"]
            NOTIFY["Notifications Service<br/>Event Consumer"]
        end

        DB[("PostgreSQL<br/>Persistent Database")]
        REDIS[("Redis<br/>Cache + Redis Streams")]
    end

    U --> FE
    FE --> NX

    NX --> AUTH
    NX --> JOBS
    NX --> APPS

    AUTH --> DB
    JOBS --> DB
    APPS --> DB

    AUTH <--> REDIS
    JOBS <--> REDIS
    APPS <--> REDIS

    APPS --> JOBS
    REDIS --> NOTIFY
```

### AWS Deployment Architecture

The following diagram represents the intended AWS deployment workflow. It is a target architecture; individual infrastructure and deployment components should be verified against the current AWS environment before treating them as deployed.

```mermaid
flowchart TB
    DEV["Developer"]
    GH["GitHub Repository"]
    CI["CI/CD Pipeline<br/>GitHub Actions / Jenkins"]
    DOCKER["Docker Images"]
    ECR["Amazon ECR<br/>Container Registry"]

    subgraph AWS["AWS Cloud"]
        subgraph VPC["Amazon VPC"]
            ALB["Application Load Balancer / Ingress"]

            subgraph EKS["Amazon EKS"]
                FE["Frontend Pod"]
                AUTH["Auth Pod"]
                JOBS["Jobs Pod"]
                APPS["Applications Pod"]
                NOTIFY["Notifications Pod"]
            end

            DB[("PostgreSQL")]
            REDIS[("Redis")]
        end
    end

    USERS["Candidates / Recruiters"]

    DEV --> GH
    GH --> CI
    CI --> DOCKER
    DOCKER --> ECR
    ECR --> EKS

    USERS --> ALB
    ALB --> FE
    FE --> AUTH
    FE --> JOBS
    FE --> APPS

    AUTH --> DB
    JOBS --> DB
    APPS --> DB

    AUTH <--> REDIS
    JOBS <--> REDIS
    APPS <--> REDIS
    REDIS --> NOTIFY
```

### Architecture Highlights

- **Microservices:** Independent services for authentication, job management, applications, and notifications.
- **Frontend and routing:** The frontend provides the user interface, while Nginx serves it and acts as a local reverse proxy.
- **Database:** PostgreSQL stores users, jobs, and application data.
- **Event communication:** Redis supports caching, rate limiting, and notification event processing through Redis Streams.
- **Containerization:** Docker packages the application services, and Docker Compose runs them together during local development.
- **Infrastructure as Code:** Terraform defines the AWS infrastructure.
- **Container registry:** Amazon ECR stores the application container images.
- **Orchestration:** Amazon EKS is the target environment for running the application containers with Kubernetes.

## Services

| Component | Container port | Responsibility |
| --- | ---: | --- |
| `frontend` | 80 | Static user interface served by Nginx; local reverse proxy. |
| `auth` | 8000 | Registration, login, and user authentication. |
| `jobs` | 8000 | Job posting, search, and management. |
| `applications` | 8000 | Candidate applications and recruiter workflow. |
| `notifications` | 8000 | Notification events consumed from Redis; email backend depends on configuration. |
| PostgreSQL | 5432 | Persistent application data for users, jobs, and applications. |
| Redis | 6379 | Cache, rate limiting, and notification event stream. |

These are **container ports**, not necessarily host ports. The current local setup was reported to use `http://localhost:8081`; an earlier snapshot mapped `8080:80`. Jenkins uses host port 8080 in the current setup. Check your current Compose port mapping before starting the application.

## Technology stack

- **Application:** Python backend services; HTML, CSS, and JavaScript frontend; Nginx.
- **Data:** PostgreSQL and Redis.
- **Containers:** Docker and Docker Compose.
- **Infrastructure as code:** Terraform with separate ECR and EKS configurations and states.
- **AWS target:** ECR, EKS, EC2 worker nodes, VPC, subnets, IAM, and related networking.
- **Orchestration:** Kubernetes.
- **Planned:** ingress and CI/CD.

## Project structure

The exact tree can differ in your current checkout. The application paths below are based on the earlier snapshot; the Terraform paths describe the intended current setup.

```text
hirehub/
├── frontend/                 # Frontend files and Dockerfile
├── services/
│   ├── auth/
│   ├── jobs/
│   ├── applications/
│   ├── notifications/
│   └── shared/hirehub/       # Shared backend code
├── scripts/                  # Includes sample-data script in earlier snapshot
├── docs/
├── docker-compose.yml
├── .env.example
├── .dockerignore
├── .gitignore
├── terraform/
│   ├── ecr/                  # Independent Terraform configuration and state
│   │   ├── versions.tf
│   │   ├── providers.tf
│   │   ├── variables.tf
│   │   ├── ecr.tf
│   │   └── outputs.tf
│   └── eks/                  # Independent Terraform configuration and state
│       ├── versions.tf
│       ├── providers.tf
│       ├── variables.tf
│       ├── vpc.tf
│       ├── eks.tf
│       └── outputs.tf
└── README.md
```

Terraform will generate `.terraform/`, `.terraform.lock.hcl`, and state files during use. Actual file names and additional folders depend on the configuration in your checkout. Keep state and local variable files out of Git.

## Prerequisites

- Ubuntu or another Docker-compatible development environment.
- Git, Docker, and the Docker Compose plugin.
- AWS CLI configured with an authorized AWS identity.
- Terraform compatible with the versions required in the project files.
- `kubectl` for interacting with EKS.
- An AWS account with access to the required ECR, EKS, EC2, VPC, IAM, and related APIs.
- Enough local disk space to build images and download Terraform providers.

Check installed tools:

```bash
docker --version
docker compose version
aws --version
terraform version
kubectl version --client
```

AWS region for this project: `ap-south-1` (Mumbai). Intended EKS cluster name: `hirehub-dev`.

## Local development

### 1. Inspect configuration

From the project root:

```bash
cd ~/hirehub
docker compose config --services
```

Inspect `docker-compose.yml` and `.env.example` before starting. `docker compose config` without `--services` can reveal resolved environment values; avoid sharing its output if it contains secrets.

### 2. Start services

```bash
docker compose up --build -d
```

`--build` builds the images defined by Compose, and `-d` runs the containers in the background. It does not start AWS infrastructure.

### 3. Check health and logs

```bash
docker compose ps
docker compose logs --tail=100
```

For a single service:

```bash
docker compose logs -f auth
```

Open the frontend at the host port defined in your current Compose file. In Aryan's current setup this is `http://localhost:8081`; Jenkins uses port `8080`.

### 4. Stop local containers

```bash
docker compose down
```

This stops and removes Compose containers and their network. It does not remove named volumes unless you explicitly add `-v`. Avoid `docker compose down -v` if you want to keep PostgreSQL data.

### Seed data and tests

An earlier snapshot included `scripts/seed.py`, `Makefile`, and service tests. Inspect the current files before running a seed script because it may create or alter records:

```bash
ls scripts
```

If your checkout contains the original Makefile targets, inspect them before running `make venv`, `make test`, or `make seed`. Demo data and credentials should never be used in a public deployment.

## Configuration

The earlier snapshot documented these settings; confirm exact names and defaults in the current code and `.env.example`.

| Variable | Purpose | Deployment guidance |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection string for database-backed services. | Use a reachable database endpoint and a secret for credentials. |
| `REDIS_URL` | Redis connection for caching, rate limits, and events. | Use a reachable Redis endpoint; configure authentication and transport security as appropriate. |
| `JWT_SECRET` | Signing/verification secret shared by services. | Use a strong secret; never commit it. |
| `ENV` | Application environment, such as development or production. | Check application validation before enabling production. |
| `AUTO_MIGRATE` | Controls startup table creation in the snapshot. | Plan schema initialization/migration explicitly before production. |
| `JOBS_URL` | Jobs service endpoint used by applications service. | Set to the correct Kubernetes Service DNS name and port. |
| `EMAIL_BACKEND` | Selects notification handling, e.g. logging or SES in the snapshot. | Configure real email and permissions only when required. |
| `LOG_LEVEL` | Controls application logging verbosity. | Avoid exposing sensitive data in logs. |

Local Compose service names such as `postgres` and `redis` resolve inside the Compose network. They do not automatically refer to services in EKS, and the PostgreSQL/Redis containers on a laptop are not automatically reachable by pods.

## API endpoints

The earlier snapshot documented the following endpoints and behavior. Verify against your current source before relying on them.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Liveness/health endpoint. |
| `GET /ready` | Readiness endpoint, including relevant dependency checks. |
| `/api/auth/*` | Authentication and account operations. |
| `/api/jobs/*` | Job search and management. |
| `/api/applications/*` | Applications and hiring workflow. |
| `/internal/*` | Internal service-to-service endpoints; do not expose through public ingress. |

The snapshot uses request IDs and a Redis Stream for notifications. Verify the current implementation before relying on these details.

## AWS deployment overview

The intended workflow is:

1. Check the active AWS identity, region, existing resources, and Terraform state.
2. Apply the ECR Terraform configuration.
3. Build the existing frontend and backend Dockerfiles and push images to ECR.
4. Apply the separate EKS Terraform configuration.
5. Configure cluster access with `kubectl`.
6. Prepare reachable PostgreSQL and Redis services, credentials, and migrations.
7. Deploy the application using Kubernetes manifests or another explicit deployment method.
8. Configure ingress, validate traffic, and add CI/CD.
9. Remove resources when finished and verify cleanup in AWS.

ECR and EKS are independent Terraform roots: each must be initialized, planned, applied, and destroyed from its own folder. The EKS stack does not delete ECR when it is destroyed.

## Terraform state and AWS checks

Check the current identity and resources before creating or deleting anything:

```bash
aws sts get-caller-identity
aws ecr describe-repositories --region ap-south-1 --query 'repositories[].repositoryName' --output table
aws eks list-clusters --region ap-south-1 --output table
```

Inspect each Terraform root separately:

```bash
cd ~/hirehub/terraform/ecr
terraform state list
```

```bash
cd ~/hirehub/terraform/eks
terraform state list
```

If the configuration uses the default local backend, each root has its own local state after apply. A state file may contain sensitive values. Do not commit it, delete it casually, or lose its backup. An older state may also exist remotely or outside the project. State does not automatically discover resources created elsewhere.

Suggested `.gitignore` entries:

```gitignore
**/.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.tfvars
*.tfvars.json
!*.tfvars.example
```

Keep `.terraform.lock.hcl` in version control to record provider selections. Secure and back up state. Remote state with proper access control, encryption, and locking is recommended when collaborating.

## ECR setup

The ECR Terraform configuration discussed for this project creates these repositories:

```text
hirehub/auth
hirehub/jobs
hirehub/applications
hirehub/notifications
hirehub/frontend
```

Review your actual Terraform files before applying. From the ECR folder:

```bash
cd ~/hirehub/terraform/ecr
terraform init
terraform fmt
terraform validate
terraform plan
```

- `init` installs providers and initializes the root.
- `fmt` formats Terraform files.
- `validate` checks configuration structure.
- `plan` previews changes without creating resources.

If the plan matches your intent and the cost is acceptable:

```bash
terraform apply
terraform output repository_urls
```

The earlier configuration uses mutable tags, scan-on-push, AES256 encryption, and `force_delete = false`. It also includes a policy that can expire images beyond the most recent 20, including tagged images. Older deployment or rollback images can therefore be removed; review the policy before relying on it.

## Build and push images

The earlier snapshot builds each backend with the **repository root as the Docker build context**, so Docker can include shared code. Its frontend build context is `frontend/`. Verify these paths and your current Dockerfiles before running the following.

Ensure the ECR repositories already exist. From the project root:

```bash
cd ~/hirehub
export AWS_REGION=ap-south-1
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
export IMAGE_TAG="dev-1"
```

Authenticate Docker to your private ECR registry:

```bash
aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin "$ECR_REGISTRY"
```

Build and push the backend images using their existing Dockerfiles:

```bash
for service in auth jobs applications notifications; do
  docker build -f "services/${service}/Dockerfile" \
    -t "${ECR_REGISTRY}/hirehub/${service}:${IMAGE_TAG}" . || break
  docker push "${ECR_REGISTRY}/hirehub/${service}:${IMAGE_TAG}" || break
done
```

The dot is the repository-root build context. `break` stops the loop at the first failed build or push; verify all four images afterward.

Build and push the frontend based on the earlier Compose configuration:

```bash
docker build -t "${ECR_REGISTRY}/hirehub/frontend:${IMAGE_TAG}" ./frontend
```

Only if the build succeeds:

```bash
docker push "${ECR_REGISTRY}/hirehub/frontend:${IMAGE_TAG}"
```

Check an image repository, replacing `auth` with each service name:

```bash
aws ecr describe-images \
  --region "$AWS_REGION" \
  --repository-name hirehub/auth \
  --query 'imageDetails[].[imageTags,imagePushedAt]' \
  --output table
```

For reproducibility, use a unique tag per release or commit rather than relying exclusively on `latest`. Ensure the image CPU architecture is compatible with the EKS node architecture.

## EKS setup

### Infrastructure

The discussed EKS Terraform root creates a VPC, public subnets, an EKS control plane, managed worker nodes, IAM roles, security groups, and core add-ons. It is a learning setup with public nodes and no NAT gateway; it is not a production networking baseline.

Review your actual configuration, endpoint access, instance type, Kubernetes version, and costs before applying. The cluster public API CIDR should contain your **current** public IP followed by `/32`. Your IP can change.

Example local `terraform/eks/terraform.tfvars`:

```hcl
cluster_endpoint_public_access_cidrs = ["YOUR_PUBLIC_IPV4/32"]
node_instance_types = ["m7i-flex.large"]
```

Replace the IP placeholder with your own address. `m7i-flex.large` was returned as Free Tier-eligible in an earlier check, but eligibility, account restrictions, regional capacity, credits, and charges can change. Two worker nodes and the EKS control plane are not necessarily free.

To check your public IP:

```bash
curl -4 https://checkip.amazonaws.com
```

Initialize and preview the EKS stack:

```bash
cd ~/hirehub/terraform/eks
terraform init
terraform fmt
terraform validate
terraform plan
```

After reviewing the plan and expected cost:

```bash
terraform apply
```

A failed apply may leave resources running. Inspect Terraform state and AWS before retrying or destroying. Do not assume a failure rolled back everything.

### Connect kubectl

After the cluster is created and the IAM identity has EKS access:

```bash
aws eks update-kubeconfig --region ap-south-1 --name hirehub-dev
kubectl get nodes
kubectl get pods -n kube-system
```

Node status should become `Ready`. Cluster API access also requires the current network IP to match the allowed CIDR and the caller to have appropriate AWS and Kubernetes permissions.

## Kubernetes deployment roadmap

These items are a **plan**, not a claim that manifests or infrastructure already exist in your checkout:

1. Inspect the current Compose file, Dockerfiles, service settings, health checks, and schema initialization.
2. Choose PostgreSQL and Redis deployments suitable for the environment. For development this might mean in-cluster services; production requires an explicit durability, backup, security, and availability design.
3. Create a namespace, ConfigMaps, and a safe secret-management mechanism. Kubernetes Secrets require additional protection; never commit plaintext credentials.
4. Create a Deployment and Service for each backend and the frontend, using the correct ECR image tags, ports, environment variables, resource requests, and probes.
5. Plan database schema initialization or migrations before exposing traffic. Avoid multiple replicas racing to modify a production schema.
6. Install and configure a suitable ingress controller and route public requests. Keep `/internal/*` private.
7. Test pod health, service DNS, database and Redis connectivity, login, job posting, applications, and notifications.
8. Decide persistence and backup behavior before storing valuable data in the cluster.

EKS does not automatically install an ingress controller just because an Ingress object exists. Load balancers and persistent volumes can add cost and may need separate cleanup.

## CI/CD roadmap

**Planned CI/CD:** validate and test code, build images, publish uniquely tagged images to ECR, and deploy a reviewed version to EKS. Use short-lived AWS credentials or workload identity where possible; grant only required permissions. Jenkins already uses host port 8080 in the local setup.

## Troubleshooting

### EKS node group: instance type not eligible

If node creation fails with `AsgInstanceLaunchFailures` and a Free Tier eligibility error, inspect the current resources first:

```bash
aws eks describe-cluster --name hirehub-dev --region ap-south-1 --query 'cluster.{Name:name,Status:status,Version:version}' --output table
aws eks list-nodegroups --cluster-name hirehub-dev --region ap-south-1 --output table
```

List eligible x86-64 instance types reported by AWS:

```bash
aws ec2 describe-instance-types \
  --region ap-south-1 \
  --filters 'Name=free-tier-eligible,Values=true' 'Name=processor-info.supported-architecture,Values=x86_64' \
  --query 'InstanceTypes[*].[InstanceType,VCpuInfo.DefaultVCpus,MemoryInfo.SizeInMiB]' \
  --output table
```

Compare the node groups in AWS with `terraform state list`. A failed apply may leave multiple or unmanaged node groups. Review a fresh Terraform plan before applying changes, and do not delete state to make a resource disappear. A failed group can continue attempting instance launches.

### Terraform asks for API CIDRs

Set `cluster_endpoint_public_access_cidrs` in the EKS root's `terraform.tfvars`, using your current public IP and `/32`. Save the file, then run `terraform plan` again. Avoid copying example addresses as if they were yours.

### Node group plan reports an unknown Kubernetes version

Check the module version and set a supported Kubernetes version explicitly in the EKS module and managed node group configuration if required. Review AWS version support and the resulting plan before applying.

### kubectl cannot connect

- Check the active AWS identity with `aws sts get-caller-identity`.
- Re-run `aws eks update-kubeconfig` for the correct cluster and region.
- Verify the cluster is active and your public IP matches the permitted API CIDR.
- Verify the IAM identity has an EKS access entry and the necessary authorization.

### Pods cannot pull images

- Verify each repository, image tag, region, and image architecture.
- Check node IAM permissions and network connectivity to ECR and its image layers.
- Inspect `kubectl describe pod <pod-name> -n <namespace>` for the exact error.

### Laptop disk is full

Check usage with `df -h` and `docker system df`. Remove only identified, unnecessary data. Do not prune Docker volumes without checking whether PostgreSQL or other important data lives there. Deleting build caches can make future builds slower.

## Cleanup and cost management

EKS control planes, EC2 nodes, EBS volumes, public IPv4 addresses, load balancers, KMS keys, ECR storage, and other resources can generate charges. Free Tier eligibility is not a guarantee of zero cost. Review current AWS pricing, billing, credits, and budgets before deployment.

Before destroying the EKS infrastructure, identify and clean up Kubernetes-created load balancers and volumes according to your data retention needs. Deleting persistent storage can permanently remove data.

Preview the EKS destroy:

```bash
cd ~/hirehub/terraform/eks
terraform plan -destroy
```

After reviewing:

```bash
terraform destroy
```

Then check for remaining clusters, node groups where applicable, EC2 instances, load balancers, volumes, public IPs, KMS resources, and other billable resources. Resources created outside the Terraform state may remain or block deletion. A KMS key pending deletion can persist for its configured waiting period.

ECR is managed separately:

```bash
cd ~/hirehub/terraform/ecr
terraform plan -destroy
```

Run `terraform destroy` only after reviewing its plan. With `force_delete = false`, repositories containing images will not be removed until those images are explicitly deleted. Inspect and preserve required images before doing so.

## Security and limitations

- Never commit AWS credentials, passwords, tokens, Terraform state, or real secret values.
- Restrict the EKS API to trusted IPs; public worker nodes are a learning compromise.
- Do not expose internal service routes to the public.
- Replace local/demo credentials and the development JWT secret in a real deployment.
- Scope IAM permissions and use protected, short-lived credentials for automation.
- The earlier snapshot described limitations including simple schema creation, no refresh tokens or resume upload, and no dead-letter queue for notification events. Verify the current implementation before presenting these as current limitations.
- Local databases, persistent data, migrations, backups, ingress, and CI/CD all require explicit implementation and testing before production use.
