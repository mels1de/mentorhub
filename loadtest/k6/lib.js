// Shared by the k6 scripts: the API address, test accounts and the mix of user actions.
import http from "k6/http";
import { check } from "k6";

export const API = `${__ENV.BASE_URL || "http://localhost:18001"}/api/v1`;
// The API allows 10 logins a minute from one address; five leave room for a rerun.
const MENTEES = 5;
const PASSWORD = "12312312";
const WORDS = [
  "engineer",
  "manager",
  "designer",
  "data",
  "mentor 42",
  "lead",
  "devops",
  "mobile",
];
const SORTS = ["rating", "price_asc", "price_desc", "newest"];

export const pick = (items) => items[Math.floor(Math.random() * items.length)];
const between = (low, high) =>
  low + Math.floor(Math.random() * (high - low + 1));

export function get(path, name, token) {
  const params = { tags: { name } };
  if (token) params.headers = { Authorization: `Bearer ${token}` };
  const res = http.get(`${API}${path}`, params);
  check(res, { "status 200": (r) => r.status === 200 });
  return res;
}

// Runs once before the test: mentor ids to open and one token per test account.
export function setup() {
  const mentors = get("/mentors?size=100&sort=rating", "setup")
    .json("items")
    .map((m) => m.id);
  if (!mentors.length) throw new Error("No mentors: run make bench-data first");
  const tokens = [];
  let status = 0;
  for (let i = 1; i <= MENTEES; i++) {
    const res = http.post(
      `${API}/auth/login`,
      JSON.stringify({
        email: `bench-mentee-${i}@example.com`,
        password: PASSWORD,
      }),
      {
        headers: { "Content-Type": "application/json" },
        tags: { name: "setup" },
      },
    );
    status = res.status;
    if (status === 200) tokens.push(res.json("access_token"));
  }
  // 429: the login limit from an earlier run; it resets within a minute.
  if (!tokens.length)
    throw new Error(`No login succeeded (last HTTP ${status})`);
  return { mentors, tokens };
}

// One visit, weighted like a catalog site: mostly reading, a few signed-in pages.
export function visit(data) {
  const roll = Math.random();
  if (roll < 0.35) {
    get("/mentors?page=1&size=20", "catalog");
  } else if (roll < 0.5) {
    const query = `min_price=${10 * between(1, 15)}&sort=${pick(SORTS)}&page=${between(1, 5)}`;
    get(`/mentors?${query}`, "catalog filtered");
  } else if (roll < 0.65) {
    get(`/mentors/${pick(data.mentors)}`, "mentor page");
  } else if (roll < 0.75) {
    const west = between(-10, 30);
    const south = between(35, 60);
    get(`/mentors/map?bbox=${west},${south},${west + 5},${south + 5}`, "map");
  } else if (roll < 0.85) {
    get(`/mentors?q=${encodeURIComponent(pick(WORDS))}`, "search");
  } else {
    const token = pick(data.tokens);
    get("/bookings", "my bookings", token);
    get("/notifications/unread-count", "unread", token);
  }
}
