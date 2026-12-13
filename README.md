# HireHub — Microservices Hiring Platform

HireHub is a job-hiring platform built as a microservices application and a practical cloud and DevOps project. Candidates can discover jobs and submit applications; recruiters can publish jobs and manage applicants through a hiring pipeline.

The project brings together a frontend, four backend services, PostgreSQL, Redis, Docker, Terraform, Amazon ECR, and Amazon EKS. The deployment roadmap includes Kubernetes ingress and CI/CD.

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

```mermaid
flowchart LR
    U["Candidates / Recruiters"]

    subgraph FRONTEND["Frontend"]
        FE["HTML, CSS, JavaScript"]
        N["Nginx Reverse Proxy"]
        FE --> N
    end

    subgraph BACKEND["Backend Microservices"]
        AUTH["Auth Service<br/>FastAPI"]
        JOBS["Jobs Service<br/>FastAPI"]
        APPS["Applications Service<br/>FastAPI"]
        NOTIFY["Notifications Service"]
    end

    DB[("PostgreSQL")]
    R[("Redis<br/>Cache + Streams")]

    U --> FE
    N --> AUTH
    N --> JOBS
    N --> APPS

    AUTH --> DB
    JOBS --> DB
    APPS --> DB

    AUTH <--> R
    JOBS <--> R
    APPS <--> R

    APPS --> JOBS
    R --> NOTIFY

    classDef user fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef frontend fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef backend fill:#f3e8ff,stroke:#9333ea,color:#581c87
    classDef database fill:#ffedd5,stroke:#ea580c,color:#7c2d12

    class U user
    class FE,N frontend
    class AUTH,JOBS,APPS,NOTIFY backend
    class DB,R database
```

### AWS Deployment Architecture

```mermaid
flowchart LR
    DEV["Developer"] --> GH["GitHub"]
    GH --> CI["CI/CD Pipeline"]
    CI --> DOCKER["Docker Images"]
    DOCKER --> ECR["Amazon ECR"]

    ECR --> EKS

    subgraph AWS["AWS Cloud"]
        subgraph EKS["Amazon EKS – Kubernetes"]
            FE["Frontend Pod"]
            AUTH["Auth Pod"]
            JOBS["Jobs Pod"]
            APPS["Applications Pod"]
            NOTIFY["Notifications Pod"]
        end

        DB[("PostgreSQL")]
        REDIS[("Redis")]
    end

    USERS["Candidates / Recruiters"] --> ALB["Load Balancer / Ingress"]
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

## Demo Login Credentials

The seed script creates demo candidate and recruiter accounts.

| Role | Email | Password |
|---|---|---|
| Candidate | `tripti.aws@gmail.com` | `Password@1234` |
|Recruiter / Hiring| `twinkle.23@gmail.com` | `12345678` |
| Recruiter / Hiring | `aryan.95@gmail.com` | `Aryan@12345` |

To create the demo accounts locally:

```powershell
pip install httpx
python scripts/seed.py http://localhost:8081
```

The script also creates additional candidate and recruiter demo accounts. These credentials are for local testing only.
