# HireHub — Microservices Hiring Platform

HireHub is a job-hiring platform where candidates can discover jobs and apply, while recruiters can publish openings and manage applications. It uses a microservices architecture with a web frontend and containerized backend services.

## Architecture

### Application Architecture

```mermaid
flowchart TB
    U["Candidates / Recruiters"] --> FE["Frontend<br/>HTML, CSS, JavaScript"]
    FE --> N["Nginx Reverse Proxy"]

    N --> AUTH["Auth Service<br/>FastAPI"]
    N --> JOBS["Jobs Service<br/>FastAPI"]
    N --> APPS["Applications Service<br/>FastAPI"]

    AUTH --> DB[("PostgreSQL")]
    JOBS --> DB
    APPS --> DB

    AUTH <--> R[("Redis")]
    JOBS <--> R
    APPS <--> R
    APPS --> JOBS
    R --> NOTIFY["Notifications Service"]
```

### AWS Deployment Architecture

```mermaid
flowchart TB
    DEV["Developer"] --> GH["GitHub"]
    GH --> CI["CI/CD Pipeline"]
    CI --> IMG["Docker Images"]
    IMG --> ECR["Amazon ECR"]
    ECR --> EKS["Amazon EKS<br/>Kubernetes"]

    USERS["Candidates / Recruiters"] --> ALB["Load Balancer / Ingress"]
    ALB --> EKS

    EKS --> FE["Frontend and Backend Pods"]
    FE --> DB[("PostgreSQL")]
    FE --> REDIS[("Redis")]
```

*The AWS diagram represents the intended deployment architecture; verify which components are currently deployed.*

## Services

| Service | Responsibility |
|---|---|
| Frontend | User interface served by Nginx |
| Auth | Registration, login, and authentication |
| Jobs | Job creation, search, and management |
| Applications | Job applications and hiring workflow |
| Notifications | Processes notification events from Redis |
| PostgreSQL | Stores application data |
| Redis | Caching, rate limiting, and event streams |

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript, Nginx
- **Backend:** Python, FastAPI
- **Database:** PostgreSQL
- **Caching and events:** Redis
- **Containers:** Docker, Docker Compose
- **Infrastructure:** Terraform, AWS
- **Cloud:** Amazon ECR, Amazon EKS
- **Orchestration:** Kubernetes
- **CI/CD:** GitHub Actions / Jenkins (deployment workflow)

## Run Locally

### Prerequisites

Install Git, Docker Desktop, and Docker Compose.

### Setup

```bash
git clone https://github.com/aryan-95/hirehub.git
cd hirehub
```

Create your local environment file if the example exists:

```bash
cp .env.example .env
```

Start the application:

```bash
docker compose up --build -d
```

Check running services:

```bash
docker compose ps
```

Open the frontend using the host port configured in `docker-compose.yml`.

Stop the application:

```bash
docker compose down
```

## AWS Deployment Overview

The planned cloud workflow is:

1. Provision AWS infrastructure using Terraform.
2. Build Docker images for the services.
3. Push images to Amazon ECR.
4. Configure access to Amazon EKS.
5. Deploy services using Kubernetes.
6. Configure ingress and the CI/CD workflow.

Check the Terraform plan and AWS costs before creating resources. Deployment components should be verified against the current AWS account and project configuration.

## Security Notes

- Do not commit `.env` files, credentials, or Terraform state.
- Use strong secrets and replace development credentials before deployment.
- Restrict access to internal service endpoints.
- Review IAM permissions and AWS network access.

