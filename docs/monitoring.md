# BO27 - Monitoring Documentation

## Logging

### Structured Logging

BO27 uses structlog for structured JSON logging.

**Configuration:**
```python
# core/logging.py
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True
)
```

### Log Levels

| Level | Use Case |
|-------|----------|
| DEBUG | Detailed debugging information |
| INFO | General operational messages |
| WARNING | Warning conditions |
| ERROR | Error conditions |
| CRITICAL | Critical failures |

### Log Format

```json
{
  "timestamp": "2026-01-26T10:00:00.000000Z",
  "level": "info",
  "logger": "bo27.services.content_generator",
  "event": "Article generated",
  "content_id": "content_abc123",
  "keywords": "artificial intelligence",
  "duration_ms": 2500
}
```

### Log Locations

| Environment | Location |
|-------------|----------|
| Development | stdout (colored) |
| Production | stdout (JSON) → CloudWatch/ELK |
| Docker | Container logs |

---

## Metrics (Planned)

### Prometheus Endpoint

```
GET /metrics
```

### Key Metrics

**Application:**
- `bo27_requests_total` - Total HTTP requests
- `bo27_request_duration_seconds` - Request latency histogram
- `bo27_active_requests` - Currently processing requests

**Content Generation:**
- `bo27_content_generated_total` - Content items generated
- `bo27_generation_duration_seconds` - Generation time histogram
- `bo27_generation_errors_total` - Generation failures

**Jobs:**
- `bo27_jobs_total` - Total jobs by status
- `bo27_job_duration_seconds` - Job processing time
- `bo27_job_retries_total` - Job retry count

**Scheduler:**
- `bo27_schedules_total` - Total schedules by status
- `bo27_pipeline_runs_total` - Pipeline executions
- `bo27_pipeline_duration_seconds` - Pipeline run time

**Deployment:**
- `bo27_deployments_total` - Deployments by target
- `bo27_deployment_errors_total` - Deployment failures

---

## Health Checks

### Application Health

```bash
curl http://localhost:2727/health
```

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "scheduler": "running"
  }
}
```

### Dependency Checks

| Dependency | Check Method |
|------------|--------------|
| MongoDB | Connection ping |
| Redis | Connection ping |
| Runware API | API status check |
| OpenRouter API | API status check |

---

## Alerting

### Recommended Alerts

| Alert | Condition | Severity |
|-------|-----------|----------|
| Service Down | Health check fails 3x | Critical |
| High Error Rate | >5% requests failing | High |
| Slow Responses | p95 latency >5s | Medium |
| Job Queue Backup | >100 pending jobs | Medium |
| MongoDB Connection | Connection pool exhausted | High |
| Redis Connection | Connection failed | High |
| API Rate Limited | Runware rate limit hit | Medium |
| Schedule Failure | Pipeline execution failed | High |

### Alert Configuration (Example - PagerDuty)

```yaml
alerts:
  - name: bo27_service_down
    condition: up == 0
    duration: 2m
    severity: critical
    notify: pagerduty

  - name: bo27_high_error_rate
    condition: rate(bo27_requests_total{status="5xx"}[5m]) / rate(bo27_requests_total[5m]) > 0.05
    duration: 5m
    severity: high
    notify: slack
```

---

## Dashboards

### Grafana Dashboard (Planned)

**Overview Panel:**
- Request rate
- Error rate
- Latency percentiles
- Active jobs

**Content Generation Panel:**
- Generation count by type
- Success/failure ratio
- Average generation time

**Scheduler Panel:**
- Active schedules
- Pipeline executions
- Success/failure count

**System Panel:**
- CPU usage
- Memory usage
- Database connections
- Redis memory

---

## Log Analysis

### Common Queries

**Find Errors:**
```bash
# Using jq
cat logs.json | jq 'select(.level == "error")'

# Using CloudWatch Insights
fields @timestamp, @message
| filter level = "error"
| sort @timestamp desc
| limit 100
```

**Content Generation Stats:**
```bash
cat logs.json | jq 'select(.event == "Article generated")' | jq -s 'length'
```

**Slow Requests:**
```bash
cat logs.json | jq 'select(.duration_ms > 5000)'
```

---

## Debugging

### Enable Debug Logging

```bash
# Environment variable
LOG_LEVEL=DEBUG python main.py

# Or in .env
LOG_LEVEL=DEBUG
```

### Request Tracing

Each request includes a correlation ID:

```json
{
  "correlation_id": "req_abc123",
  "event": "Request received",
  "path": "/api/v1/content/generate"
}
```

Track request through logs:
```bash
cat logs.json | jq 'select(.correlation_id == "req_abc123")'
```

---

## Performance Monitoring

### Key Performance Indicators

| KPI | Target | Alert Threshold |
|-----|--------|-----------------|
| API Latency (p50) | <200ms | >500ms |
| API Latency (p95) | <1s | >2s |
| API Latency (p99) | <2s | >5s |
| Error Rate | <1% | >5% |
| Article Generation | <30s | >60s |
| Image Generation | <60s | >120s |
| Uptime | >99.9% | <99% |

### Database Performance

```javascript
// MongoDB slow query log
db.setProfilingLevel(1, { slowms: 100 })

// View slow queries
db.system.profile.find().sort({ ts: -1 }).limit(10)
```

---

## Incident Response

### Runbook: Service Down

1. Check health endpoint
2. Check container/process status
3. Check MongoDB connectivity
4. Check Redis connectivity
5. Review recent logs for errors
6. Restart service if needed
7. Escalate if not resolved

### Runbook: High Error Rate

1. Identify error type from logs
2. Check external API status (Runware, OpenRouter)
3. Check database performance
4. Check for rate limiting
5. Review recent deployments
6. Rollback if needed

### Runbook: Job Queue Backup

1. Check job status distribution
2. Check for webhook delivery issues
3. Check Runware API status
4. Manually retry failed jobs
5. Scale up if needed
