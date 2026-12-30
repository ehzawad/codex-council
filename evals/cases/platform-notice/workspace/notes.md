# Notes for the update round

Services (both are containers at our hosting partner)
- orders-api: Node.js 26.15.0 since 10 December. Public. nginx terminates TLS and forwards every
  request to it over HTTP/1.1. Three containers. orders-api.js is the handler.
- webhook-worker: Node.js 24.23.0. Partners register with a public key in PEM format; the worker
  reads it with crypto.createPublicKey() inside a try/catch and rejects the registration on an error.

GitHub
- One private repository in our organization, GitHub Team plan.
- release.yml and docs-sync.yml run on main. Both need a token for a second repository and get it
  from our GitHub App; its private key is the Actions secret ORG_APP_KEY.
- dependabot.yml: npm, weekly on Monday.
- Four laptops with GitHub CLI 2.107. Everyone signed in through the browser in spring.

Where things are
- The staging load test runs against POST /orders. Results: grafana.internal/d/orders-staging
  (needs the company network).
- The hosting partner has a year-end freeze from 21 December to 4 January. The office keeps the
  contract.
- Next regular update round: 18 January.
