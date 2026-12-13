FROM nginx:1.27-alpine
ENV DNS_RESOLVER=127.0.0.11 \
    AUTH_UPSTREAM=auth:8000 \
    JOBS_UPSTREAM=jobs:8000 \
    APPLICATIONS_UPSTREAM=applications:8000
COPY templates/ /etc/nginx/templates/
COPY proxy_params /etc/nginx/proxy_params
COPY index.html styles.css app.js /usr/share/nginx/html/
EXPOSE 80
