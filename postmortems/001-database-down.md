# Postmortem 001: Database down

**Date:** 27 December 2026
**Duration:** about 32 minutes (17:27:10 to 17:58:58)
**Impact:** Short link creation failed with server errors while the database was down. This was a planned test, and the traffic was my own test traffic.

## Summary
I stopped the Postgres pod on purpose to test monitoring and alerting. The app could not reach the database and returned 5xx errors. The alert fired and a Telegram message reached me. I restored the database and restarted the app, and the system recovered with no data lost.

## Timeline (Sri Lanka time, UTC+5:30)
- 17:25:25: Baseline checked, everything healthy
- 17:27:10: Scaled Postgres to 0 replicas (the cause)
- 17:32:30: Alert rule went Pending (errors detected)
- 17:33:30: Alert went Firing
- 17:34: Telegram firing message arrived
- 17:58:58: Scaled Postgres back to 1 replica, new pod started
- 17:59:27: Restarted the app so it reconnected to the database
- 18:00:30: Alert returned to Normal
- 18:03: Telegram resolved message arrived

## Root cause
The database pod was stopped, and the app has a single database connection path with no retry and no fallback. It also only recovers after a manual restart.

## What went well
- The alert fired and the Telegram message arrived about 30 seconds later
- The Postgres volume kept all data through the outage
- Kubernetes started a new database pod immediately when I asked
- The alert resolved by itself about 1.5 minutes after recovery

## What went badly
- It took about 6 minutes 20 seconds from stopping the database to the alert firing. Part of that is the 1 minute evaluation interval and the 1 minute pending period, and part is that errors only exist once requests arrive
- I had to restart the app by hand after the database came back
- Link creation failed completely, with no friendly error message
- The "resolved" Telegram message arrived about 2.5 minutes after the alert went Normal
- Prometheus has no volume, so its graph history is lost when it restarts

## Action items
- [ ] Make the app retry the database connection instead of needing a restart
- [ ] Add a readiness check that tests the database, so Kubernetes knows the app is unhealthy
- [ ] Replace "any 5xx" with an SLO burn-rate alert
- [ ] Check Grafana notification policy timings (group interval) and shorten them so resolve messages arrive faster
- [ ] Add a volume for Prometheus so graph history survives restarts

## Lessons
A volume protected the data, but it did not protect the service. The app stayed broken until I restarted it by hand, so recovery needs its own fix. Alert timing is a design choice too: the delays I set for the evaluation and pending period decide how fast I find out.

## Evidence
![Alert state history](images/alert-history.png)