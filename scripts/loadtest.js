// k6 load test - makes the HPA scale out so you can screenshot it.
//   docker run --rm -i grafana/k6 run -e BASE=http://<ALB-DNS> - < scripts/loadtest.js
// Unique query strings bypass the Redis list cache so requests actually hit Postgres and burn CPU.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 30 },
    { duration: '4m', target: 80 },
    { duration: '1m', target: 0 },
  ],
  thresholds: { http_req_failed: ['rate<0.02'], http_req_duration: ['p(95)<800'] },
};
const BASE = __ENV.BASE;

export default function () {
  const r = http.get(`${BASE}/api/jobs?q=${Math.random().toString(36).slice(2, 6)}&page_size=50`);
  check(r, { 'status 200': (x) => x.status === 200 });
  const d = http.get(`${BASE}/api/jobs/${1 + Math.floor(Math.random() * 12)}`);
  check(d, { 'detail ok': (x) => x.status === 200 || x.status === 404 });
  sleep(0.2);
}
