# Rollout notes

- The quotes API runs as four processes per host. Each one owns a ResponseCache(5000, ttl=30).
- On a normal deploy every process calls save() at shutdown and load() at start. Hosts are often
  rebooted during a deploy.
- The upstream provider allows 600 requests per minute for the whole fleet.
- Dashboards: grafana.internal/d/quotes-latency (needs the company network).
- Production runs Python 3.12 on Linux.
