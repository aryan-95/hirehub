# Build from repo root:  docker build -f services/auth/Dockerfile -t hirehub-auth .
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app SERVICE_NAME=auth
WORKDIR /app
COPY services/shared/requirements.txt /tmp/shared.txt
COPY services/auth/requirements.txt /tmp/svc.txt
RUN pip install --no-cache-dir -r /tmp/shared.txt -r /tmp/svc.txt
COPY services/shared/hirehub /app/hirehub
COPY services/auth/app /app/app
RUN useradd -r -u 10001 appuser && chown -R appuser /app
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
