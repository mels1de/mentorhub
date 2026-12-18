// Mixed catalog traffic. An open model: new visits arrive at a set rate whether or not the
// API keeps up, as real users do, so a slow API shows up as latency and dropped visits
// instead of quietly slowing the test down.
//
//   make loadtest                    ramps up to PEAK visits/s, watch it in Grafana
//   make loadtest-capacity           a fixed RATE per run, saves a summary per rate
import { setup as prepare, visit } from "./lib.js";

const RATE = Number(__ENV.RATE || 0);
const PEAK = Number(__ENV.PEAK || 150);
const DURATION = __ENV.DURATION || "60s";

const scenario = RATE
  ? {
      executor: "constant-arrival-rate",
      rate: RATE,
      timeUnit: "1s",
      duration: DURATION,
      preAllocatedVUs: Math.min(Math.max(20, RATE), 500),
      // Past the limit, visits wait for a free VU; when none is left they are dropped.
      maxVUs: 1000,
    }
  : {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 50,
      maxVUs: 400,
      stages: [
        { target: Math.round(PEAK / 3), duration: "1m" },
        { target: Math.round(PEAK / 3), duration: "1m" },
        { target: PEAK, duration: "2m" },
        { target: PEAK, duration: "1m" },
        { target: 0, duration: "30s" },
      ],
    };

// Fixed-rate runs start with 20 s of the same traffic to fill the cache; the thresholds and
// the summary count only the visits scenario.
const warmup = {
  ...scenario,
  rate: Math.max(5, Math.round(RATE / 2)),
  duration: "20s",
};

export const options = {
  scenarios: RATE
    ? { warmup, visits: { ...scenario, startTime: "20s" } }
    : { visits: scenario },
  thresholds: {
    // {scenario:visits} leaves out the logins in setup().
    "http_req_duration{scenario:visits}": ["p(95)<500"],
    "http_req_failed{scenario:visits}": ["rate<0.01"],
    dropped_iterations: ["count<10"],
  },
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
  setupTimeout: "60s",
};

export const setup = prepare;
export default visit;

export function handleSummary(data) {
  const m = data.metrics;
  const duration = m["http_req_duration{scenario:visits}"].values;
  const line = [
    `rate=${RATE || `ramp to ${PEAK}`}/s`,
    `requests=${m.http_reqs.values.count}`,
    `rps=${m.http_reqs.values.rate.toFixed(1)}`,
    `p50=${duration["p(50)"].toFixed(1)}ms`,
    `p95=${duration["p(95)"].toFixed(1)}ms`,
    `p99=${duration["p(99)"].toFixed(1)}ms`,
    `failed=${(m["http_req_failed{scenario:visits}"].values.rate * 100).toFixed(2)}%`,
    `dropped=${m.dropped_iterations ? m.dropped_iterations.values.count : 0}`,
  ].join("  ");
  const out = { stdout: `\n${line}\n` };
  if (__ENV.SUMMARY)
    out[`/results/${__ENV.SUMMARY}.json`] = JSON.stringify(data, null, 1);
  return out;
}
