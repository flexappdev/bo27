# BO27 - Database Schema

## Overview

BO27 uses MongoDB 7.0 with async operations via Motor driver.

**Database Name:** `BO27DB`

---

## Collections

### 1. content

Stores all generated content items.

**Schema:**
```javascript
{
  "_id": ObjectId,
  "content_type": "article" | "image" | "video" | "audio",
  "status": "draft" | "generating" | "generated" | "reviewing" | "approved" | "published" | "archived" | "failed",

  // Common fields
  "keywords": {
    "primary": String,
    "secondary": [String],
    "long_tail": [String],
    "tags": [String]
  },
  "title": String,
  "description": String,
  "source_url": String,        // Original source if any
  "asset_url": String,         // Generated asset URL
  "local_path": String,        // Local file path
  "job_id": String,            // Reference to jobs collection
  "metadata": Object,          // Flexible metadata

  // Timestamps
  "created_at": ISODate,
  "updated_at": ISODate,
  "published_at": ISODate,

  // Type-specific fields (embedded based on content_type)
  // For articles:
  "article": {
    "intro": String,
    "sections": [{
      "heading": String,
      "content": String
    }],
    "cta": String,
    "word_count": Number,
    "reading_time_minutes": Number,
    "wiki_source": String,
    "llm_model": String
  },

  // For images:
  "image": {
    "prompt": String,
    "negative_prompt": String,
    "width": Number,
    "height": Number,
    "model": String,
    "seed": Number,
    "steps": Number
  },

  // For videos:
  "video": {
    "prompt": String,
    "duration_seconds": Number,
    "width": Number,
    "height": Number,
    "model": String,
    "frame_image_url": String,
    "fps": Number
  },

  // For audio:
  "audio": {
    "prompt": String,
    "text_to_speech": String,
    "duration_seconds": Number,
    "format": String,
    "model": String,
    "voice_id": String
  }
}
```

**Indexes:**
```javascript
db.content.createIndex({ "content_type": 1, "status": 1 })
db.content.createIndex({ "created_at": -1 })
db.content.createIndex({ "keywords.primary": 1 })
db.content.createIndex({ "job_id": 1 })
```

---

### 2. jobs

Tracks async generation jobs.

**Schema:**
```javascript
{
  "_id": ObjectId,
  "task_uuid": String,         // External API task ID (unique)
  "content_id": String,        // Reference to content
  "job_type": "image" | "video" | "audio",
  "status": "pending" | "queued" | "processing" | "success" | "failed" | "cancelled" | "retrying",
  "priority": Number,          // 0-100, higher = more urgent

  // Generation parameters
  "prompt": String,
  "model": String,
  "parameters": Object,        // Type-specific parameters

  // Results
  "result": {
    "url": String,
    "metadata": Object
  },

  // Retry tracking
  "attempts": Number,
  "max_attempts": Number,      // Default: 3
  "last_error": String,

  // Webhook
  "webhook_url": String,
  "webhook_received": Boolean,

  // Timestamps
  "created_at": ISODate,
  "updated_at": ISODate,
  "started_at": ISODate,
  "completed_at": ISODate
}
```

**Indexes:**
```javascript
db.jobs.createIndex({ "task_uuid": 1 }, { unique: true })
db.jobs.createIndex({ "status": 1, "created_at": -1 })
db.jobs.createIndex({ "content_id": 1 })
db.jobs.createIndex({ "job_type": 1, "status": 1 })
```

---

### 3. schedules

Stores pipeline schedules.

**Schema:**
```javascript
{
  "_id": ObjectId,
  "name": String,
  "description": String,
  "enabled": Boolean,

  // Timing configuration
  "frequency": "once" | "hourly" | "daily" | "weekly" | "monthly" | "cron",
  "cron_expression": String,   // For frequency: "cron"
  "run_at": String,            // "HH:MM" for daily
  "day_of_week": Number,       // 0-6 for weekly
  "day_of_month": Number,      // 1-31 for monthly
  "timezone": String,          // Default: "UTC"

  // Pipeline configuration
  "pipeline": {
    "keywords": {
      "primary": String,
      "secondary": [String],
      "long_tail": [String],
      "tags": [String]
    },
    "content_types": [String], // ["article", "image", ...]
    "image_count": Number,
    "include_video": Boolean,
    "include_audio": Boolean,
    "tone": String,
    "section_count": Number,
    "auto_deploy": Boolean,
    "deploy_targets": [String] // ["s3", "ec2"]
  },

  // Execution statistics
  "last_run_at": ISODate,
  "next_run_at": ISODate,
  "run_count": Number,
  "success_count": Number,
  "failure_count": Number,
  "last_error": String,

  // Timestamps
  "created_at": ISODate,
  "updated_at": ISODate
}
```

**Indexes:**
```javascript
db.schedules.createIndex({ "enabled": 1, "next_run_at": 1 })
db.schedules.createIndex({ "name": 1 }, { unique: true })
```

---

## Enums

### ContentType
```python
class ContentType(str, Enum):
    ARTICLE = "article"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
```

### ContentStatus
```python
class ContentStatus(str, Enum):
    DRAFT = "draft"
    GENERATING = "generating"
    GENERATED = "generated"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    PUBLISHED = "published"
    ARCHIVED = "archived"
    FAILED = "failed"
```

### JobStatus
```python
class JobStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"
```

### ScheduleFrequency
```python
class ScheduleFrequency(str, Enum):
    ONCE = "once"
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CRON = "cron"
```

---

## Repository Pattern

The database module (`core/database.py`) implements a repository pattern:

### Content Repository
```python
async def save_content(content: ContentItem) -> str
async def get_content(content_id: str) -> ContentItem | None
async def list_content(
    content_type: str = None,
    status: str = None,
    limit: int = 50,
    skip: int = 0
) -> list[ContentItem]
async def update_content(content_id: str, updates: dict) -> bool
async def delete_content(content_id: str) -> bool
```

### Job Repository
```python
async def save_job(job: Job) -> str
async def get_job(job_id: str) -> Job | None
async def get_job_by_task_uuid(task_uuid: str) -> Job | None
async def update_job_status(job_id: str, status: str, result: dict = None) -> bool
async def list_pending_jobs(job_type: str = None) -> list[Job]
```

### Schedule Repository
```python
async def save_schedule(schedule: Schedule) -> str
async def get_schedule(schedule_id: str) -> Schedule | None
async def list_schedules(enabled_only: bool = False) -> list[Schedule]
async def list_active_schedules() -> list[Schedule]
async def update_schedule(schedule_id: str, updates: dict) -> bool
async def update_schedule_run(
    schedule_id: str,
    success: bool,
    next_run_at: datetime,
    error: str = None
) -> bool
async def delete_schedule(schedule_id: str) -> bool
```

---

## Connection Management

```python
# Singleton database instance
_db: AsyncIOMotorDatabase = None

async def connect_db():
    """Initialize MongoDB connection."""
    global _db
    client = AsyncIOMotorClient(settings.database.uri)
    _db = client[settings.database.db_name]

async def close_db():
    """Close MongoDB connection."""
    global _db
    if _db:
        _db.client.close()
        _db = None

def get_database() -> AsyncIOMotorDatabase:
    """Get database instance."""
    return _db
```

---

## Backup & Maintenance

### Backup
```bash
mongodump --uri="mongodb://localhost:27017" --db=BO27DB --out=/backup/
```

### Restore
```bash
mongorestore --uri="mongodb://localhost:27017" --db=BO27DB /backup/BO27DB/
```

### Index Maintenance
```javascript
// Rebuild indexes
db.content.reIndex()
db.jobs.reIndex()
db.schedules.reIndex()
```
