# URL Shortener: running a small app like it's in production

![CI](https://github.com/Kevi28JM/url-shortener/actions/workflows/ci.yml/badge.svg)

A small URL shortener (FastAPI + PostgreSQL) that I built to practise
Site Reliability Engineering (SRE): containers, Kubernetes, monitoring,
SLOs, alerting, CI/CD and breaking things on purpose.

The app is simple on purpose. The goal of this project is everything around it.

## What it covers

| Area | What I did |
|------|------------|
| App | FastAPI service with `POST /shorten`, `GET /{code}`, `GET /health` and `GET /metrics` |
| Containers | Dockerfile, image built and run with Docker |
| Kubernetes | Local `kind` cluster, Deployments, Services, Secret, liveness and readiness probes |
| Storage | PersistentVolumeClaim for Postgres and Grafana, so data survives pod restarts |
| Self-healing | Deleted pods and watched Kubernetes replace them, scaled the app to 3 replicas |
| Monitoring | Prometheus scraping `/metrics`, Grafana dashboard (requests, errors, latency, success rate) |
| SLO | 99% of requests succeed. See [SLO.md](SLO.md) |
| Alerting | Grafana alert rule sending Telegram messages when the app returns 5xx errors |
| CI | GitHub Actions builds the image and publishes it to GitHub Container Registry |
| CD | Cluster pulls `ghcr.io/kevi28jm/url-shortener:latest` and rolls out the new pod |
| Infrastructure as code | Terraform practised against Floci (a local AWS emulator) in `terraform-practice/` |

## Architecture

```
git push -> GitHub Actions -> builds image -> GHCR
                                               |
                                               v
 user -> Service -> shortener pod(s) -> postgres pod -> volume
                          |
                  /metrics (scraped every 15s)
                          v
                     Prometheus -> Grafana -> alert -> Telegram
```

## Project layout

```
main.py                  the FastAPI app
Dockerfile               builds the app image
k8s/                     Kubernetes manifests (app, postgres)
k8s/monitoring/          Prometheus and Grafana manifests
terraform-practice/      Terraform examples run against Floci
.github/workflows/ci.yml CI pipeline
SLO.md                   service level objectives and error budget
postmortems/             incident write-ups
```

## Run it yourself

You need Docker Desktop, WSL2 (Ubuntu), `kubectl` and `kind`.

```bash
# 1. Create a local cluster
kind create cluster

# 2. Deploy the database and the app
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/app.yaml

# 3. Deploy monitoring
kubectl apply -f k8s/monitoring/prometheus.yaml
kubectl apply -f k8s/monitoring/grafana.yaml

# 4. Check everything is running
kubectl get pods

# 5. Open the app
kubectl port-forward service/shortener 8000:80
# then visit http://localhost:8000/docs

# 6. Open Grafana (login: admin / admin123, demo only)
kubectl port-forward service/grafana 3000:3000
# then visit http://localhost:3000
```

The passwords in the manifests are demo values for a local cluster only.
For anything real, they would come from a proper secret store.

## Monitoring

Useful queries (they ignore `/health` and `/metrics` so only real traffic counts):

```
# requests per second
sum(rate(http_requests_total{handler!~"/health|/metrics"}[1m]))

# errors per second
sum(rate(http_requests_total{status="5xx"}[1m])) or vector(0)

# success rate over 15 minutes
100 * (1 - (
  sum(increase(http_requests_total{status="5xx", handler!~"/health|/metrics"}[15m]))
  /
  sum(increase(http_requests_total{handler!~"/health|/metrics"}[15m]))
)) or vector(100)
```

## Reliability practice

I test the system by breaking it on purpose and writing postmortems.

- **Database down:** stopped Postgres, watched the success rate drop below the
  99% SLO, the alert fire and the data survive on the volume.
  See [postmortems/](postmortems/).

## What learned

- Pods are disposable. Anything that must survive needs a volume.
- Probes decide whether Kubernetes sends traffic to a pod.
- An SLO turns "is it reliable?" into a number, and the error budget decides what to do next.
- Alerts need a pending period so one blip does not wake you up.
- CI builds and publishes the image. CD gets it running. They are separate steps.
