# BO27 - API Reference

## Base URL

```
http://localhost:2727/api/v1
```

## Authentication

Currently no authentication required. API key authentication planned for v1.1.0.

---

## Health

### GET /health

Check application health status.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0"
}
```

---

## Content Generation

### POST /api/v1/content/generate

Generate a single content item.

**Request Body:**
```json
{
  "content_type": "article",
  "keywords": {
    "primary": "artificial intelligence",
    "secondary": ["machine learning", "deep learning"],
    "long_tail": ["AI trends 2026"],
    "tags": ["tech", "AI"]
  },
  "tone": "professional",
  "section_count": 5,
  "image_settings": {
    "width": 1024,
    "height": 1024,
    "prompt": "futuristic AI visualization",
    "negative_prompt": "blurry, low quality"
  }
}
```

**Content Types:**
- `article` - LLM-generated article
- `image` - AI-generated image
- `video` - AI-generated video
- `audio` - AI-generated audio

**Response:**
```json
{
  "success": true,
  "content_id": "content_abc123",
  "content_type": "article",
  "status": "generated",
  "title": "Artificial Intelligence Trends",
  "asset_url": null,
  "job_id": null
}
```

---

### POST /api/v1/content/bundle

Generate a complete content bundle (article + media).

**Request Body:**
```json
{
  "keywords": {
    "primary": "machine learning"
  },
  "image_count": 3,
  "include_video": false,
  "include_audio": false,
  "tone": "informative",
  "section_count": 5
}
```

**Response:**
```json
{
  "success": true,
  "article_id": "content_article_123",
  "image_job_ids": ["job_img_1", "job_img_2", "job_img_3"],
  "video_job_id": null,
  "audio_job_id": null
}
```

---

### GET /api/v1/content/{content_id}

Retrieve content by ID.

**Response:**
```json
{
  "id": "content_abc123",
  "content_type": "article",
  "status": "generated",
  "keywords": {
    "primary": "artificial intelligence"
  },
  "title": "AI Trends 2026",
  "description": "Exploring the latest...",
  "asset_url": null,
  "created_at": "2026-01-26T10:00:00Z",
  "updated_at": "2026-01-26T10:05:00Z"
}
```

---

### GET /api/v1/content

List content with optional filters.

**Query Parameters:**
- `content_type` - Filter by type (article/image/video/audio)
- `status` - Filter by status
- `limit` - Max results (default: 50)
- `skip` - Offset for pagination

**Response:**
```json
{
  "items": [...],
  "total": 100,
  "limit": 50,
  "skip": 0
}
```

---

## Schedules

### POST /api/v1/schedules

Create a new schedule.

**Request Body:**
```json
{
  "name": "Daily Tech Content",
  "description": "Generate tech articles daily",
  "frequency": "daily",
  "run_at": "09:00",
  "timezone": "UTC",
  "pipeline": {
    "keywords": {
      "primary": "technology trends"
    },
    "content_types": ["article", "image"],
    "image_count": 2,
    "auto_deploy": true,
    "deploy_targets": ["s3"]
  }
}
```

**Frequencies:**
- `once` - Run once at specified time
- `hourly` - Run every hour
- `daily` - Run daily at `run_at` time
- `weekly` - Run weekly on `day_of_week`
- `monthly` - Run monthly on `day_of_month`
- `cron` - Custom `cron_expression`

**Response:**
```json
{
  "success": true,
  "schedule_id": "schedule_abc123",
  "name": "Daily Tech Content",
  "enabled": true,
  "frequency": "daily",
  "next_run_at": "2026-01-27T09:00:00Z"
}
```

---

### GET /api/v1/schedules

List all schedules.

**Query Parameters:**
- `enabled_only` - Only return enabled schedules (default: false)

**Response:**
```json
{
  "schedules": [
    {
      "id": "schedule_abc123",
      "name": "Daily Tech Content",
      "enabled": true,
      "frequency": "daily",
      "next_run_at": "2026-01-27T09:00:00Z",
      "last_run_at": "2026-01-26T09:00:00Z",
      "run_count": 15,
      "success_count": 14,
      "failure_count": 1
    }
  ]
}
```

---

### GET /api/v1/schedules/{schedule_id}

Get schedule details.

---

### POST /api/v1/schedules/{schedule_id}/run

Trigger immediate execution.

**Response:**
```json
{
  "success": true,
  "message": "Pipeline execution started"
}
```

---

### POST /api/v1/schedules/{schedule_id}/pause

Pause a schedule.

---

### POST /api/v1/schedules/{schedule_id}/resume

Resume a paused schedule.

---

### DELETE /api/v1/schedules/{schedule_id}

Delete a schedule.

---

### GET /api/v1/scheduler/status

Get overall scheduler status.

**Response:**
```json
{
  "running": true,
  "job_count": 5,
  "pending_jobs": 2
}
```

---

## Deployment

### POST /api/v1/deploy

Deploy content to targets.

**Request Body:**
```json
{
  "content_ids": ["content_abc123", "content_def456"],
  "targets": ["s3", "ec2"],
  "s3_options": {
    "acl": "public-read",
    "prefix": "content/"
  },
  "ec2_options": {
    "path": "/var/www/content/"
  }
}
```

**Response:**
```json
{
  "success": true,
  "deployed_count": 2,
  "failed_count": 0,
  "targets": ["s3", "ec2"],
  "urls": [
    "https://bucket.s3.amazonaws.com/content/abc123.html",
    "https://bucket.s3.amazonaws.com/content/def456.html"
  ],
  "errors": []
}
```

---

### GET /api/v1/deploy/status/{content_id}

Get deployment status for content.

**Response:**
```json
{
  "content_id": "content_abc123",
  "deployed": true,
  "targets": {
    "s3": {
      "deployed": true,
      "url": "https://..."
    },
    "ec2": {
      "deployed": true,
      "path": "/var/www/..."
    }
  }
}
```

---

### POST /api/v1/deploy/rollback/{content_id}

Rollback deployment.

**Query Parameters:**
- `target` - Target to rollback (s3/ec2, default: s3)

---

## Jobs

### GET /api/v1/jobs/{job_id}

Get job status by ID.

**Response:**
```json
{
  "success": true,
  "job_id": "job_abc123",
  "task_uuid": "runware_task_xyz",
  "status": "success",
  "progress": 100,
  "result_url": "https://...",
  "error_message": null,
  "created_at": "2026-01-26T10:00:00Z",
  "completed_at": "2026-01-26T10:01:30Z"
}
```

**Job Statuses:**
- `pending` - Job created, not started
- `queued` - Submitted to external API
- `processing` - Being processed
- `success` - Completed successfully
- `failed` - Failed after retries
- `cancelled` - Manually cancelled
- `retrying` - Retrying after failure

---

### GET /api/v1/jobs/task/{task_uuid}

Get job by external task UUID.

---

## Webhooks

### POST /api/v1/webhooks/runware

Receive Runware API callbacks.

**Request Body:** (from Runware)
```json
{
  "taskUUID": "runware_task_xyz",
  "status": "completed",
  "output": {
    "url": "https://..."
  }
}
```

---

## Error Responses

All endpoints return errors in this format:

```json
{
  "success": false,
  "error": {
    "code": "CONTENT_NOT_FOUND",
    "message": "Content with ID content_xyz not found"
  }
}
```

**Error Codes:**
- `VALIDATION_ERROR` - Invalid request data
- `CONTENT_NOT_FOUND` - Content ID not found
- `SCHEDULE_NOT_FOUND` - Schedule ID not found
- `JOB_NOT_FOUND` - Job ID not found
- `GENERATION_FAILED` - Content generation failed
- `DEPLOYMENT_FAILED` - Deployment failed
- `EXTERNAL_API_ERROR` - External API call failed
- `DATABASE_ERROR` - Database operation failed
