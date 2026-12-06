# SLOs for the URL shortener

## Availability
- **Promise:** 99% of requests succeed (no 5xx errors), measured over 15 minutes
- **Error budget:** 1% of requests may fail. Example: out of 1,000 requests, 10 can fail
- **How I measure it:** Prometheus counts requests with `http_requests_total`, and Grafana shows the success rate
- **Not counted:** /health and /metrics, since those are checks by Kubernetes and Prometheus, not real users
- **404 errors:** not counted as failures, because a user asking for a wrong link is not the app breaking

## Speed
- **Promise:** 95% of requests finish in under 200ms
- **How I measure it:** the response time graph in Grafana

## What I do when the budget is used up
- Stop adding new features
- Find the cause and fix it
- Write a postmortem explaining what happened and how to prevent it