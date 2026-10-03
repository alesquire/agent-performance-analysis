// k6 gRPC load for the demo's product-catalog service (task 04). Method of task 03 (petclinic.js), gRPC instead of HTTP.
//
// ONE continuous scenario for the whole run (warmup + measure); phases and latency windows are tags derived from
// elapsed time (a new scenario would start a new VU pool and reconnect all at once, see task 01 tests.md §11).
// Open model (default): ramping-arrival-rate, 10 % -> 100 % of RATE over the first half of the warmup (at most
// 120 s), then constant RATE. Closed model (MODE=closed, calibration): VUS virtual users back to back.
// Each VU keeps one gRPC (HTTP/2) connection, opened on its first iteration.
//
// Tags on every request: phase = warmup | measure, win = m000, m001, ... (WINDOW-second slices of measure).
// Env: RATE (req/s), WARMUP (s), MEASURE (s), WINDOW (s, default 60), ADDR, SUMMARY, MODE, VUS
import grpc from 'k6/net/grpc';
import { check } from 'k6';
import { Counter, Rate } from 'k6/metrics';
import exec from 'k6/execution';

const ADDR = __ENV.ADDR || '127.0.0.1:3550';
const RATE = parseInt(__ENV.RATE || '100');
const WARMUP = parseInt(__ENV.WARMUP || '60');
const MEASURE = parseInt(__ENV.MEASURE || '60');
const WINDOW = Math.min(parseInt(__ENV.WINDOW || '60'), MEASURE);
const MODE = __ENV.MODE || 'open';
const VUS = parseInt(__ENV.VUS || '64');

const client = new grpc.Client();
client.load([], 'demo.proto');

const reqs = new Counter('reqs');
const failed = new Rate('failed');

// The 10 products of the demo's init.sql.
const IDS = ['OLJCESPC7Z', '66VCHSJNUP', '1YMWWN1N4O', 'L9ECAV7KIM', '2ZYFJ3GM2N',
             '0PUK6V6EV0', 'LS4PSXUNUM', '9SIQT8TOJO', '6E92ZMYYFZ', 'HQTGWGPNH4'];
const QUERIES = ['telescope', 'solar', 'lens', 'binoculars', 'book'];
const rnd = (a) => a[Math.floor(Math.random() * a.length)];

// Read-only mix, shaped after the demo frontend: product pages (GetProduct) dominate, the home page lists
// all products, search is rare.
const MIX = [
  [60, () => ['oteldemo.ProductCatalogService/GetProduct', { id: rnd(IDS) }]],
  [30, () => ['oteldemo.ProductCatalogService/ListProducts', {}]],
  [10, () => ['oteldemo.ProductCatalogService/SearchProducts', { query: rnd(QUERIES) }]],
];
const TOTAL = MIX.reduce((s, [w]) => s + w, 0);
function pick() {
  let r = Math.random() * TOTAL;
  for (const [w, f] of MIX) {
    if ((r -= w) < 0) return f();
  }
  return MIX[0][1]();
}

// VU pool: at ~1 ms latency the steady state needs RATE/1000 busy VUs; RATE/100 leaves 10x headroom. The cap keeps a
// stalled app from making k6 open thousands of connections; then k6 drops iterations (a request shortfall per window).
const PRE_VUS = Math.max(50, Math.ceil(RATE / 100));
const MAX_VUS = Math.max(1000, 2 * PRE_VUS);
const RAMP = Math.max(1, Math.min(120, Math.floor(WARMUP / 2)));

const load = MODE === 'closed'
  ? { executor: 'constant-vus', vus: VUS, duration: `${WARMUP + MEASURE}s` }
  : {
      executor: 'ramping-arrival-rate',
      startRate: Math.max(1, Math.floor(RATE / 10)),
      timeUnit: '1s',
      stages: [
        { target: RATE, duration: `${RAMP}s` },
        { target: RATE, duration: `${WARMUP - RAMP + MEASURE}s` },
      ],
      preAllocatedVUs: PRE_VUS,
      maxVUs: MAX_VUS,
    };

// Thresholds on sub-metrics force k6 to report them separately in the summary.
const thresholds = {
  'grpc_req_duration{phase:measure}': ['max>=0'],
  'failed{phase:measure}': ['rate>=0'],
  'reqs{phase:measure}': ['count>=0'],
  'dropped_iterations': ['count>=0'],
};
const WINDOWS = Math.ceil(MEASURE / WINDOW);
const winName = (i) => `m${String(i).padStart(3, '0')}`;
for (let i = 0; i < WINDOWS; i++) {
  thresholds[`grpc_req_duration{win:${winName(i)}}`] = ['max>=0'];
  thresholds[`reqs{win:${winName(i)}}`] = ['count>=0'];
}

export const options = {
  scenarios: { load },
  thresholds,
  summaryTrendStats: ['min', 'avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  if (exec.vu.iterationInInstance === 0) client.connect(ADDR, { plaintext: true, timeout: '5s' });
  const elapsed = (Date.now() - exec.scenario.startTime) / 1000;
  const measuring = elapsed >= WARMUP;
  const tags = measuring
    ? { phase: 'measure', win: winName(Math.min(WINDOWS - 1, Math.floor((elapsed - WARMUP) / WINDOW))) }
    : { phase: 'warmup', win: 'warmup' };
  const [method, body] = pick();
  const res = client.invoke(method, body, { tags, timeout: '10s' });
  const ok = res && res.status === grpc.StatusOK;
  reqs.add(1, tags);
  failed.add(!ok, tags);
  check(res, { 'status OK': () => ok }, tags);
}

export function handleSummary(data) {
  const out = {};
  if (__ENV.SUMMARY) out[__ENV.SUMMARY] = JSON.stringify(data, null, 1);
  return out;
}
