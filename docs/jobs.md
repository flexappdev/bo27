# BO27 - Job Processing Documentation

## Overview

Jobs track async content generation operations (images, videos, audio) that are processed by external APIs (Runware).

---

## Job Lifecycle

### 1. Job Creation

When a content generation request is received for async content types:

```python
job = Job(
    task_uuid=None,           # Set when submitted to API
    content_id=content_id,    # Reference to content
    job_type="image",         # image/video/audio
    status=JobStatus.PENDING,
    priority=50,              # 0-100
    prompt=request.prompt,
    model=request.model,
    parameters={...},
    max_attempts=3,
    created_at=datetime.utcnow()
)
await db.save_job(job)
```

### 2. API Submission

Job is submitted to Runware API:

```python
# Submit to Runware
response = await runware_client.generate_image(
    prompt=job.prompt,
    webhook_url=f"{base_url}/api/v1/webhooks/runware"
)

# Update job with task UUID
await db.update_job(job.id, {
    "status": JobStatus.QUEUED,
    "task_uuid": response.task_uuid,
    "started_at": datetime.utcnow()
})
```

### 3. Webhook Processing

When Runware completes processing:

```python
@app.post("/api/v1/webhooks/runware")
async def handle_runware_webhook(payload: dict):
    task_uuid = payload["taskUUID"]
    job = await db.get_job_by_task_uuid(task_uuid)

    if payload["status"] == "completed":
        await db.update_job(job.id, {
            "status": JobStatus.SUCCESS,
            "result": {"url": payload["output"]["url"]},
            "webhook_received": True,
            "completed_at": datetime.utcnow()
        })

        # Update content
        await db.update_content(job.content_id, {
            "status": ContentStatus.GENERATED,
            "asset_url": payload["output"]["url"]
        })
    else:
        await handle_job_failure(job, payload.get("error"))
```

---

## Job Status Transitions

| From | To | Trigger |
|------|-----|---------|
| - | PENDING | Job created |
| PENDING | QUEUED | Submitted to API |
| QUEUED | PROCESSING | API starts processing |
| PROCESSING | SUCCESS | Webhook: completed |
| PROCESSING | FAILED | Webhook: failed (no retries left) |
| PROCESSING | RETRYING | Webhook: failed (retries available) |
| RETRYING | QUEUED | Retry submitted |
| * | CANCELLED | Manual cancellation |

---

## Retry Logic

### Configuration

```python
class Job:
    max_attempts: int = 3
    attempts: int = 0
    last_error: str = None
```

### Retry Process

```python
async def handle_job_failure(job: Job, error: str):
    job.attempts += 1
    job.last_error = error

    if job.attempts < job.max_attempts:
        # Schedule retry with exponential backoff
        delay = 2 ** job.attempts  # 2, 4, 8 seconds
        job.status = JobStatus.RETRYING

        await asyncio.sleep(delay)
        await resubmit_job(job)
    else:
        # Max retries exceeded
        job.status = JobStatus.FAILED
        await update_content_failed(job.content_id)

    await db.update_job(job.id, job.dict())
```

---

## Job Types

### Image Job

```python
{
    "job_type": "image",
    "prompt": "A futuristic city at sunset",
    "model": "runware/sdxl",
    "parameters": {
        "width": 1024,
        "height": 1024,
        "negative_prompt": "blurry, low quality",
        "seed": null,
        "steps": 30
    }
}
```

### Video Job

```python
{
    "job_type": "video",
    "prompt": "A drone flying over mountains",
    "model": "runware/video-gen",
    "parameters": {
        "duration_seconds": 10,
        "width": 1280,
        "height": 720,
        "fps": 30,
        "frame_image_url": null  # Optional starting frame
    }
}
```

### Audio Job

```python
{
    "job_type": "audio",
    "prompt": "Upbeat electronic music",
    "model": "runware/audio-gen",
    "parameters": {
        "duration_seconds": 60,
        "format": "mp3",
        "text_to_speech": null,  # For TTS jobs
        "voice_id": null         # For TTS jobs
    }
}
```

---

## Job Monitoring

### Get Job Status

```bash
# By job ID
curl http://localhost:2727/api/v1/jobs/{job_id}

# By task UUID
curl http://localhost:2727/api/v1/jobs/task/{task_uuid}
```

### Response

```json
{
  "success": true,
  "job_id": "job_abc123",
  "task_uuid": "runware_xyz789",
  "status": "processing",
  "progress": 50,
  "job_type": "image",
  "attempts": 1,
  "max_attempts": 3,
  "created_at": "2026-01-26T10:00:00Z",
  "started_at": "2026-01-26T10:00:01Z",
  "completed_at": null
}
```

---

## Job Priority

Jobs can be prioritized from 0 (lowest) to 100 (highest):

```python
# High priority job
job = Job(
    priority=90,
    ...
)

# Normal priority (default)
job = Job(
    priority=50,
    ...
)
```

Priority affects:
- Order in processing queue
- Retry scheduling

---

## Webhook Configuration

### Runware Webhook Payload

**Success:**
```json
{
  "taskUUID": "runware_task_123",
  "status": "completed",
  "output": {
    "url": "https://runware.cdn/image_123.png",
    "width": 1024,
    "height": 1024,
    "seed": 12345
  }
}
```

**Failure:**
```json
{
  "taskUUID": "runware_task_123",
  "status": "failed",
  "error": {
    "code": "CONTENT_POLICY",
    "message": "Content violates policy"
  }
}
```

### Webhook URL Format

```
{BASE_URL}/api/v1/webhooks/runware
```

Configure `BASE_URL` in environment to be publicly accessible.

---

## Database Queries

### Find Pending Jobs

```python
async def list_pending_jobs(job_type: str = None):
    query = {"status": JobStatus.PENDING}
    if job_type:
        query["job_type"] = job_type
    return await db.jobs.find(query).sort("priority", -1).to_list(100)
```

### Find Stale Jobs

```python
async def find_stale_jobs(timeout_minutes: int = 30):
    cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)
    return await db.jobs.find({
        "status": {"$in": [JobStatus.QUEUED, JobStatus.PROCESSING]},
        "started_at": {"$lt": cutoff}
    }).to_list(100)
```

### Job Statistics

```python
async def get_job_stats():
    pipeline = [
        {"$group": {
            "_id": "$status",
            "count": {"$sum": 1}
        }}
    ]
    return await db.jobs.aggregate(pipeline).to_list(None)
```

---

## Error Handling

### Common Errors

| Error | Cause | Resolution |
|-------|-------|------------|
| `RATE_LIMITED` | API rate limit exceeded | Automatic retry with backoff |
| `CONTENT_POLICY` | Content violates policy | Mark failed, log for review |
| `MODEL_UNAVAILABLE` | Model temporarily down | Retry after delay |
| `TIMEOUT` | Processing took too long | Retry or mark failed |
| `INVALID_PARAMETERS` | Bad request to API | Mark failed, fix parameters |

### Error Logging

```python
logger.error(
    "Job failed",
    job_id=job.id,
    task_uuid=job.task_uuid,
    job_type=job.job_type,
    attempts=job.attempts,
    error=error_message
)
```
