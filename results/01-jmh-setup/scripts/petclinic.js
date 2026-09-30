// k6 load for Spring PetClinic.
// Open model (constant arrival rate), so queueing delay shows up in latency (no coordinated omission).
// Scenarios run back to back: "warmup" (JIT settling, discarded; ramped, see rampScenario), then the measure phase split into
// consecutive windows "m000", "m001", ... of WINDOW seconds, all tagged phase=measure.
// The windows give latency percentiles over time (flatness check); phase=measure gives the totals.
//
// Env: RATE (req/s), WARMUP (s), MEASURE (s), WINDOW (s, default 60), BASE_URL, SUMMARY (output json path)
// Calibration mode: MODE=closed VUS=<n> runs a closed loop with n VUs to find max throughput.
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const RATE = parseInt(__ENV.RATE || '100');
const WARMUP = parseInt(__ENV.WARMUP || '60');
const MEASURE = parseInt(__ENV.MEASURE || '60');
const WINDOW = Math.min(parseInt(__ENV.WINDOW || '60'), MEASURE);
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

// VU pool: at ~1 ms latency the steady state needs < 50 VUs. The cap keeps a stalled app from making k6 open
// thousands of connections (WSL mirrored networking allows only 4096 ephemeral ports); if the app cannot keep
// up, k6 reports dropped_iterations instead.
const PRE_VUS = Math.max(50, Math.ceil(RATE / 20));
const MAX_VUS = 1000;

function openScenario(startTime, duration, phase) {
  return {
    executor: 'constant-arrival-rate',
    rate: RATE,
    timeUnit: '1s',
    duration: `${duration}s`,
    startTime: `${startTime}s`,
    preAllocatedVUs: PRE_VUS,
    maxVUs: MAX_VUS,
    tags: { phase },
  };
}

// Warmup ramps from 10 % to 100 % of RATE over its first half, so the cold JVM compiles under growing load
// instead of being overloaded at full rate.
function rampScenario(startTime, duration, phase) {
  const ramp = Math.max(1, Math.floor(duration / 2));
  return {
    executor: 'ramping-arrival-rate',
    startRate: Math.max(1, Math.floor(RATE / 10)),
    timeUnit: '1s',
    stages: [{ target: RATE, duration: `${ramp}s` }, { target: RATE, duration: `${duration - ramp}s` }],
    startTime: `${startTime}s`,
    preAllocatedVUs: PRE_VUS,
    maxVUs: MAX_VUS,
    tags: { phase },
  };
}

function closedScenario(startTime, duration, phase) {
  return { executor: 'constant-vus', vus: VUS, duration: `${duration}s`, startTime: `${startTime}s`, tags: { phase } };
}

const scenario = MODE === 'closed' ? closedScenario : openScenario;

const scenarios = { warmup: MODE === 'closed' ? scenario(0, WARMUP, 'warmup') : rampScenario(0, WARMUP, 'warmup') };
// Thresholds on sub-metrics force k6 to report them separately in the summary.
const thresholds = {
  'http_req_duration{phase:measure}': ['max>=0'],
  'http_req_failed{phase:measure}': ['rate>=0'],
  'http_reqs{phase:measure}': ['count>=0'],
  'iterations{phase:measure}': ['count>=0'],
  'dropped_iterations{phase:measure}': ['count>=0'],
};
const windows = Math.ceil(MEASURE / WINDOW);
for (let i = 0; i < windows; i++) {
  const name = `m${String(i).padStart(3, '0')}`;
  const len = Math.min(WINDOW, MEASURE - i * WINDOW);
  scenarios[name] = scenario(WARMUP + i * WINDOW, len, 'measure');
  thresholds[`http_req_duration{scenario:${name}}`] = ['max>=0'];
  thresholds[`http_reqs{scenario:${name}}`] = ['count>=0'];
}

export const options = {
  discardResponseBodies: true,
  scenarios,
  thresholds,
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
