# 0034 — Metrics with Prometheus and Grafana

**Context.** The thesis needs real numbers (latency, throughput, background jobs), and a demo
needs a way to show that the system is healthy. Logs answer "what happened to this request";
they don't show rates or percentiles over time.

**Decision.**
1. **Prometheus pulls `/metrics`** from every part every 15 s: the API
   (`prometheus-fastapi-instrumentator`, one registry per app), Celery through Flower (it
   already listens to task events), RabbitMQ's built-in exporter (per queue), and the official
   Postgres and Redis exporters. A target that stops answering shows up as `up == 0`.
2. **Grafana with a provisioned dashboard** (`infra/grafana/`): the dashboard and the data
   source live in git. Anyone gets the same view after `make obs-up`, with nothing to click.
3. **Percentiles from histograms.** p50/p95/p99 come from `histogram_quantile` over the
   fine-grained, unlabelled latency histogram; per-endpoint numbers use averages, because the
   per-endpoint histogram has only a few buckets.
4. **Workers are counted as RabbitMQ consumers**, not with Flower's "online" flag: Flower keeps
   a killed container "online" until it hears that it stopped.
5. **Alert rules without delivery**: five rules (target down, 5xx above 5%, p95 above 500 ms, a
   queue without a worker, a backlog) are evaluated and shown in Prometheus. Alertmanager with
   e-mail or Telegram is left for a deployed system.
6. **A separate Compose profile**, so the everyday stack stays light. `/metrics` is not proxied
   by nginx, so it is not public.

**Alternatives.**
- *Push to a hosted service (Grafana Cloud, Datadog)*: no containers to run, but the data
  leaves the machine and needs an account and keys.
- *OpenTelemetry collector with traces*: shows one request across services, but is much more to
  set up; metrics answer the thesis questions.
- *Custom business counters in the API*: the per-endpoint request rate already shows bookings
  and messages; counters can be added when a question needs them.

**Consequences.** Four more containers when the profile is on (about 370 MB of RAM, Grafana most of it). The metrics
are kept 15 days. With several API processes `prometheus_client` would need multiprocess mode;
the API runs one process per container, so replicas are scraped one by one.

**Update (streamed responses).** The AI match and the assistant stream their answers for
20–30 s over server-sent events. Counted to the end of the stream, each looked like a
30-second request: p95 jumped to several seconds whenever someone used AI, and `SlowApi`
would have fired. Latency now ends when the response starts
(`should_exclude_streaming_duration`); for JSON responses that differs by microseconds. How
long the model takes is a property of the model, not of the API.
