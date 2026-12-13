#!/usr/bin/env python3
"""Seed demo data through the public API.  Usage: python scripts/seed.py [base_url]"""
import sys
import time

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
PASSWORD = "Password123!"
RECRUITERS = [("Priya Sharma", "priya@techcorp.dev", "TechCorp"), ("Liam Chen", "liam@cloudnine.dev", "CloudNine"),
              ("Sara Khan", "sara@datawave.dev", "DataWave")]
CANDIDATES = [("Aryan Demo", "aryan@candidate.dev"), ("Meera Nair", "meera@candidate.dev")]
JOBS = [
    ("DevOps Engineer", "Bengaluru", "full-time", True, 1800000, 3200000, ["AWS", "Terraform", "Kubernetes", "CI/CD"], "Own our EKS platform, GitHub Actions pipelines and Terraform modules. You will drive reliability, cost optimisation and developer experience."),
    ("Site Reliability Engineer", "Hyderabad", "full-time", True, 2200000, 3800000, ["Prometheus", "Grafana", "Linux", "Python"], "Define SLOs, run incident response and build observability for a high-traffic marketplace."),
    ("Cloud Cost Analyst (FinOps)", "Pune", "contract", False, 900000, 1500000, ["AWS", "FinOps", "SQL"], "Analyse AWS spend, build chargeback reports and recommend rightsizing and savings plans."),
    ("Backend Developer (Python)", "Delhi", "full-time", False, 1500000, 2600000, ["Python", "FastAPI", "PostgreSQL"], "Build and scale REST APIs for our hiring platform. Strong fundamentals in databases and testing expected."),
    ("Platform Engineer", "Remote", "full-time", True, 2500000, 4200000, ["Kubernetes", "ArgoCD", "Helm", "Go"], "Build the internal developer platform: golden paths, GitOps and self-service infrastructure."),
    ("DevOps Intern", "Noida", "internship", False, 240000, 360000, ["Docker", "Linux", "Git"], "Learn CI/CD, containers and cloud basics alongside a senior DevOps team."),
    ("Security Engineer (DevSecOps)", "Mumbai", "full-time", True, 2000000, 3600000, ["Trivy", "Vault", "IAM", "AWS"], "Shift security left: image scanning, secret management, policy-as-code and threat modelling."),
    ("Frontend Engineer", "Bengaluru", "full-time", True, 1400000, 2400000, ["JavaScript", "React", "CSS"], "Craft fast, accessible interfaces for millions of job seekers."),
    ("Data Engineer", "Chennai", "full-time", False, 1700000, 3000000, ["Spark", "Airflow", "AWS", "SQL"], "Design batch and streaming pipelines powering our analytics platform."),
    ("QA Automation Engineer", "Gurugram", "part-time", True, 600000, 900000, ["Playwright", "Python", "CI"], "Automate end-to-end tests and keep our release pipeline green."),
    ("Cloud Solutions Architect", "Remote", "full-time", True, 3000000, 5200000, ["AWS", "Architecture", "Networking"], "Design resilient multi-account AWS architectures for enterprise customers."),
    ("Machine Learning Engineer", "Bengaluru", "full-time", True, 2400000, 4000000, ["Python", "PyTorch", "MLOps"], "Ship ranking and matching models to production with solid MLOps practices."),
]


def wait_ready(client):
    for _ in range(60):
        try:
            if client.get("/api/jobs").status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(2)
    sys.exit("stack never became ready")


def session(client, email, name, role):
    r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD, "full_name": name, "role": role})
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def main():
    with httpx.Client(base_url=BASE, timeout=15) as c:
        wait_ready(c)
        if c.get("/api/jobs?page_size=1").json()["total"] > 0:
            print("jobs already exist - skipping job seeding")
        else:
            heads = [(session(c, e, n, "recruiter"), co) for n, e, co in RECRUITERS]
            for i, (title, loc, jtype, remote, smin, smax, skills, desc) in enumerate(JOBS):
                h, company = heads[i % len(heads)]
                c.post("/api/jobs", headers=h, json={"title": title, "company": company, "location": loc, "job_type": jtype,
                       "remote": remote, "salary_min": smin, "salary_max": smax, "skills": skills, "description": desc}).raise_for_status()
            print(f"seeded {len(JOBS)} jobs")
        for n, e in CANDIDATES:
            session(c, e, n, "candidate")
        print(f"\nDemo logins (password: {PASSWORD})")
        for n, e, _ in RECRUITERS:
            print(f"  recruiter  {e}")
        for n, e in CANDIDATES:
            print(f"  candidate  {e}")


if __name__ == "__main__":
    main()
