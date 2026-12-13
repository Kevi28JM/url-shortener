![CI](https://github.com/Kevi28JM/url-shortener/actions/workflows/ci.yml/badge.svg)
# URL Shortener (SRE practice project)

A tiny URL shortener built with FastAPI + PostgreSQL, used to practise SRE:
SLOs, Prometheus metrics, Docker, Kubernetes, load testing with k6, and failure drills.

## Endpoints
- `POST /shorten` - body `{"url": "https://..."}` returns a short code
- `GET /{code}` - redirects to the original URL
- `GET /health` - returns `ok`
- `GET /metrics` - Prometheus metrics

## Run with Docker
```bash
docker network create sre-net

docker run -d --name pg --network sre-net \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=shortener \
  -p 5432:5432 postgres:16

docker build -t url-shortener .

docker run -d --name shortener --network sre-net -p 8000:8000 \
  -e DATABASE_URL=postgresql://postgres:postgres@pg:5432/shortener \
  url-shortener
```

## Planned SLOs
- 99% of redirects succeed
- 95% of redirects complete in under 200ms

## Roadmap
- [x] Basic API
- [ ] Dockerfile
- [ ] Redis cache
- [ ] Kubernetes deployment
- [ ] Prometheus + Grafana
- [ ] k6 load tests
- [ ] Failure drills and postmortems
