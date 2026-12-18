// The catalog with and without the Redis cache, at the same request rate:
//   hit  – the same filters every time, so all but the first answer come from Redis;
//   miss – a different min_price every time, so every request goes to Postgres.
// Both are slow enough for the API to keep up, so the numbers are latency, not queueing.
import { get } from "./lib.js";

const RATE = Number(__ENV.RATE || 10);
const common = {
  executor: "constant-arrival-rate",
  rate: RATE,
  timeUnit: "1s",
  duration: "45s",
  preAllocatedVUs: 20,
  maxVUs: 100,
};

export const options = {
  scenarios: {
    hit: { ...common, exec: "hit" },
    miss: { ...common, exec: "miss", startTime: "50s" },
  },
  // Thresholds on each scenario make k6 report its numbers separately.
  thresholds: {
    "http_req_duration{scenario:hit}": ["p(95)<10000"],
    "http_req_duration{scenario:miss}": ["p(95)<10000"],
  },
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
};

export function hit() {
  get("/mentors?page=1&size=20&min_price=50", "catalog cached");
}

export function miss() {
  const price = (10 + Math.random() * 100).toFixed(2);
  get(`/mentors?page=1&size=20&min_price=${price}`, "catalog uncached");
}

export function handleSummary(data) {
  const lines = ["hit", "miss"].map((s) => {
    const v = data.metrics[`http_req_duration{scenario:${s}}`].values;
    return `${s.padEnd(5)} p50=${v["p(50)"].toFixed(1)}ms p95=${v["p(95)"].toFixed(1)}ms p99=${v["p(99)"].toFixed(1)}ms`;
  });
  const out = { stdout: `\n${lines.join("\n")}\n` };
  if (__ENV.SUMMARY)
    out[`/results/${__ENV.SUMMARY}.json`] = JSON.stringify(data, null, 1);
  return out;
}
