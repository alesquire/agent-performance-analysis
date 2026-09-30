// k6 load for Spring PetClinic.
// Open model (constant arrival rate), so queueing delay shows up in latency (no coordinated omission).
// Two scenarios run back to back: "warmup" (JIT settling, discarded) and "measure" (reported).
//
// Env: RATE (req/s), WARMUP (s), MEASURE (s), BASE_URL, SUMMARY (output json path)
// Calibration mode: MODE=closed VUS=<n> runs a closed loop with n VUs to find max throughput.
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const RATE = parseInt(__ENV.RATE || '100');
const WARMUP = parseInt(__ENV.WARMUP || '60');
const MEASURE = parseInt(__ENV.MEASURE || '60');
const MODE = __ENV.MODE || 'open';
const VUS = parseInt(__ENV.VUS || '64');

// Read-only mix: writes would grow the H2 database during a 30 min run and make runs drift.
const MIX = [
  [10, () => '/'],
  [10, () => '/owners/find'],
  [20, () => '/owners?lastName='],
  [15, () => '/owners?lastName=Davis'],
  [30, () => `/owners/${1 + Math.floor(Math.random() * 10)}`],
  [15, () => '/vets.html'],
];
const TOTAL = MIX.reduce((s, [w]) => s + w, 0);

function pick() {
  let r = Math.random() * TOTAL;
  for (const [w, path] of MIX) {
    if ((r -= w) < 0) return path();
  }
  return MIX[0][1]();
}

function openScenario(startTime, duration) {
  return {
    executor: 'constant-arrival-rate',
    rate: RATE,
    timeUnit: '1s',
    duration: `${duration}s`,
    startTime: `${startTime}s`,
    preAllocatedVUs: Math.max(20, Math.ceil(RATE / 10)),
    maxVUs: Math.max(200, RATE),
  };
}

function closedScenario(startTime, duration) {
  return { executor: 'constant-vus', vus: VUS, duration: `${duration}s`, startTime: `${startTime}s` };
}

const scenario = MODE === 'closed' ? closedScenario : openScenario;

export const options = {
  discardResponseBodies: true,
  scenarios: {
    warmup: scenario(0, WARMUP),
    measure: scenario(WARMUP, MEASURE),
  },
  // Thresholds on sub-metrics force k6 to report them separately in the summary.
  thresholds: {
    'http_req_duration{scenario:measure}': ['max>=0'],
    'http_req_failed{scenario:measure}': ['rate>=0'],
    'http_reqs{scenario:measure}': ['count>=0'],
    'iterations{scenario:measure}': ['count>=0'],
    'dropped_iterations{scenario:measure}': ['count>=0'],
  },
  summaryTrendStats: ['min', 'avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'p(99.9)', 'max'],
};

export default function () {
  const res = http.get(BASE + pick());
  check(res, { 'status 200': (r) => r.status === 200 });
}

export function handleSummary(data) {
  const out = {};
  if (__ENV.SUMMARY) out[__ENV.SUMMARY] = JSON.stringify(data, null, 1);
  return out;
}
