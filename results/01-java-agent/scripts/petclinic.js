// k6 load for Spring PetClinic.
//
// ONE continuous scenario for the whole run (warmup + measure). Phases and latency windows are tags derived
// from elapsed time, NOT separate scenarios: every k6 scenario has its own VU pool, and starting a new one
// makes hundreds of fresh VUs connect at the same instant. That overflowed Tomcat's accept queue (100),
// the kernel dropped SYNs, clients retried after 1-3 s, and the app sat idle for seconds (tests.md §11).
//
// Open model (default): ramping-arrival-rate, 10 % -> 100 % of RATE over the first half of the warmup (at most 120 s),
// then constant RATE until the end. Queueing delay shows up in latency (no coordinated omission).
// Closed model (MODE=closed, calibration): VUS virtual users back to back.
//
// Tags on every request: phase = warmup | measure, win = m000, m001, ... (WINDOW-second slices of measure).
// Env: RATE (req/s), WARMUP (s), MEASURE (s), WINDOW (s, default 60), BASE_URL, SUMMARY, MODE, VUS
import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const RATE = parseInt(__ENV.RATE || '100');
const WARMUP = parseInt(__ENV.WARMUP || '60');
const MEASURE = parseInt(__ENV.MEASURE || '60');
const WINDOW = Math.min(parseInt(__ENV.WINDOW || '60'), MEASURE);
const MODE = __ENV.MODE || 'open';
const VUS = parseInt(__ENV.VUS || '64');
// Task 09 small rates: WARMRATE (req/s) held until WARMHI seconds, then RATE (0 = idle) for the rest; unset = the profile below.
const WARMRATE = parseInt(__ENV.WARMRATE || '0');
const WARMHI = parseInt(__ENV.WARMHI || '0');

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
// thousands of connections (WSL mirrored networking allows only 4096 ephemeral ports per source address);
// if the app cannot keep up, k6 drops iterations instead, which shows as a request shortfall per window.
const PRE_VUS = Math.max(50, Math.ceil(Math.max(RATE, WARMRATE) / 20));
const MAX_VUS = 1000;
// Ramp: half the warmup, at most 120 s (JIT settles within ~60 s; the rest of the warmup runs at full RATE).
const RAMP = Math.max(1, Math.min(120, Math.floor(WARMUP / 2)));

const load = MODE === 'closed'
  ? { executor: 'constant-vus', vus: VUS, duration: `${WARMUP + MEASURE}s` }
  : {
      executor: 'ramping-arrival-rate',
      startRate: Math.max(1, Math.floor((WARMRATE > 0 ? WARMRATE : RATE) / 10)),
      timeUnit: '1s',
      stages: WARMRATE > 0 && WARMHI > 30
        ? [
            { target: WARMRATE, duration: '30s' },
            { target: WARMRATE, duration: `${WARMHI - 30}s` },
            { target: RATE, duration: '1s' },
            { target: RATE, duration: `${WARMUP + MEASURE - WARMHI - 1}s` },
          ]
        : [
            { target: RATE, duration: `${RAMP}s` },
            { target: RATE, duration: `${WARMUP - RAMP + MEASURE}s` },
          ],
      preAllocatedVUs: PRE_VUS,
      maxVUs: MAX_VUS,
    };

// Thresholds on sub-metrics force k6 to report them separately in the summary.
const thresholds = {
  'http_req_duration{phase:measure}': ['max>=0'],
  'http_req_failed{phase:measure}': ['rate>=0'],
  'http_reqs{phase:measure}': ['count>=0'],
  'dropped_iterations': ['count>=0'],
};
const WINDOWS = Math.ceil(MEASURE / WINDOW);
const winName = (i) => `m${String(i).padStart(3, '0')}`;
for (let i = 0; i < WINDOWS; i++) {
  thresholds[`http_req_duration{win:${winName(i)}}`] = ['max>=0'];
  thresholds[`http_reqs{win:${winName(i)}}`] = ['count>=0'];
}

export const options = {
  discardResponseBodies: true,
  scenarios: { load },
  thresholds,
  // p50 / p90 / p99 are reported; p99.9 was dropped as not meaningful for this study (user decision).
  summaryTrendStats: ['min', 'avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  const elapsed = (Date.now() - exec.scenario.startTime) / 1000;
  const measuring = elapsed >= WARMUP;
  const tags = measuring
    ? { phase: 'measure', win: winName(Math.min(WINDOWS - 1, Math.floor((elapsed - WARMUP) / WINDOW))) }
    : { phase: 'warmup', win: 'warmup' };
  const res = http.get(BASE + pick(), { tags });
  check(res, { 'status 200': (r) => r.status === 200 }, tags);
}

export function handleSummary(data) {
  const out = {};
  if (__ENV.SUMMARY) out[__ENV.SUMMARY] = JSON.stringify(data, null, 1);
  return out;
}
