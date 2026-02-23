# BO27 - Architecture Documentation

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         BO27 System                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐       │
│  │   FastAPI    │◄──►│   MongoDB    │    │    Redis     │       │
│  │   Server     │    │   (BO27DB)   │    │  (Job Store) │       │
│  └──────┬───────┘    └──────────────┘    └──────────────┘       │
│         │                                                        │
│  ┌──────┴───────────────────────────────────────────────┐       │
│  │                    Services Layer                     │       │
│  ├──────────────┬───────────────┬───────────────────────┤       │
│  │  Content     │   Scheduler   │     Deployment        │       │
│  │  Generator   │   Service     │     Service           │       │
│  └──────┬───────┴───────┬───────┴───────────┬───────────┘       │
│         │               │                   │                    │
└─────────┼───────────────┼───────────────────┼────────────────────┘
          │               │                   │
          ▼               ▼                   ▼
    ┌──────────┐    ┌──────────┐       ┌──────────┐
    │OpenRouter│    │APScheduler│       │  AWS S3  │
    │ Runware  │    │          │       │  AWS EC2 │
    └──────────┘    └──────────┘       └──────────┘
```

---

## Layer Architecture

### 1. API Layer (`main.py`)

- FastAPI application entry point
- Route registration
- Middleware configuration (CORS)
- Lifespan management (startup/shutdown)
- Health check endpoint

### 2. Configuration Layer (`config/`)

```python
config/
└── settings.py          # Pydantic Settings classes
    ├── AppSettings      # Application config
    ├── DatabaseSettings # MongoDB config
    ├── RunwareSettings  # Runware API config
    ├── OpenRouterSettings # LLM API config
    ├── S3Settings       # AWS S3 config
    ├── EC2Settings      # AWS EC2 config
    └── SchedulerSettings # APScheduler config
```

### 3. Core Layer (`core/`)

```python
core/
├── database.py    # MongoDB async wrapper + Repository pattern
├── logging.py     # Structured logging with structlog
└── exceptions.py  # Custom exception hierarchy
```

### 4. Models Layer (`models/`)

```python
models/
├── content.py     # ContentItem, ArticleContent, ImageContent, etc.
├── jobs.py        # Job tracking model
├── requests.py    # API request DTOs
├── responses.py   # API response DTOs
└── schedules.py   # Schedule and Pipeline models
```

### 5. Services Layer (`services/`)

```python
services/
├── content_generator/
│   ├── service.py           # Main orchestrator
│   ├── article_generator.py # LLM article generation
│   ├── image_generator.py   # Runware image generation
│   ├── video_generator.py   # Runware video generation
│   ├── audio_generator.py   # Runware audio generation
│   └── clients.py           # External API clients
├── scheduler/
│   ├── service.py           # APScheduler wrapper
│   ├── pipeline.py          # Pipeline executor
│   └── triggers.py          # Trigger factory
└── deployment/
    ├── service.py           # Deployment orchestrator
    ├── s3_deployer.py       # S3 upload service
    └── ec2_deployer.py      # EC2 SSH/SCP service
```

---

## Data Flow

### Content Generation Flow

```
1. API Request
   POST /api/v1/content/generate
   │
2. ContentGeneratorService.generate()
   │
   ├─► ArticleGenerator (sync)
   │   └─► OpenRouterClient → LLM API
   │       └─► Save to MongoDB
   │
   ├─► ImageGenerator (async)
   │   └─► RunwareClient → Runware API
   │       └─► Create Job → Webhook callback
   │
   ├─► VideoGenerator (async)
   │   └─► RunwareClient → Runware API
   │       └─► Create Job → Webhook callback
   │
   └─► AudioGenerator (async)
       └─► RunwareClient → Runware API
           └─► Create Job → Webhook callback

3. Webhook Callback
   POST /api/v1/webhooks/runware
   │
   └─► Update Job → Update Content → Mark Complete
```

### Scheduled Pipeline Flow

```
1. APScheduler Trigger
   │
2. Pipeline.execute(schedule)
   │
   ├─► ContentGeneratorService.generate_content_bundle()
   │   └─► Generate article + media
   │
   ├─► DeploymentService.deploy()
   │   └─► Upload to S3/EC2
   │
   └─► Update Schedule Stats
       └─► last_run_at, run_count, success_count
```

---

## Database Design

### Collections

```
BO27DB/
├── content        # Generated content items
├── jobs           # Async job tracking
└── schedules      # Pipeline schedules
```

### Indexes

```javascript
// content collection
db.content.createIndex({ "content_type": 1, "status": 1 })
db.content.createIndex({ "created_at": -1 })
db.content.createIndex({ "keywords.primary": 1 })

// jobs collection
db.jobs.createIndex({ "task_uuid": 1 }, { unique: true })
db.jobs.createIndex({ "status": 1, "created_at": -1 })
db.jobs.createIndex({ "content_id": 1 })

// schedules collection
db.schedules.createIndex({ "enabled": 1, "next_run_at": 1 })
```

---

## External Integrations

### OpenRouter API

- **Purpose**: LLM text generation for articles
- **Model**: anthropic/claude-3-haiku (default)
- **Flow**: Synchronous request/response
- **Rate Limits**: Per API key

### Runware API

- **Purpose**: Image, video, audio generation
- **Flow**: Asynchronous with webhooks
- **Process**:
  1. Submit generation request
  2. Receive task_uuid
  3. Wait for webhook callback
  4. Retrieve generated asset URL

### AWS S3

- **Purpose**: Content storage and delivery
- **Operations**: Upload, delete, list
- **ACL**: public-read (configurable)

### AWS EC2

- **Purpose**: Server deployment
- **Method**: SSH/SCP file transfer
- **Auth**: SSH key authentication

---

## Concurrency Model

### Async/Await

- All I/O operations use async/await
- Motor for async MongoDB operations
- HTTPX for async HTTP requests

### Job Processing

- Jobs created for async operations
- Webhook-based completion notification
- Automatic retry on failure (3 attempts)

### Scheduler

- APScheduler with AsyncIOScheduler
- Redis job store for persistence
- Configurable max_instances per job

---

## Error Handling

### Exception Hierarchy

```python
BO27Error (base)
├── DatabaseError        # MongoDB operations
├── ContentGenerationError  # Generation failures
├── DeploymentError      # S3/EC2 failures
├── SchedulerError       # APScheduler issues
├── ExternalAPIError     # API call failures
└── ValidationError      # Input validation
```

### Error Recovery

- Automatic retry with exponential backoff
- Dead letter logging for failed jobs
- Graceful degradation on external API failures

---

## Security Considerations

### Configuration

- All secrets via environment variables
- No secrets committed to code
- .env.example as template

### API Security (Planned)

- API key authentication
- Rate limiting
- Request validation

### Deployment Security

- SSH key authentication for EC2
- IAM roles for S3 access
- HTTPS for all external calls

---

## Scalability

### Horizontal Scaling

- Stateless application design
- Redis-backed scheduler state
- MongoDB connection pooling

### Vertical Scaling

- Configurable worker counts
- Async I/O for high concurrency
- Connection pool sizing

---

## Deployment Architecture

### Development

```
Local Machine
├── Python venv
├── MongoDB (local/Docker)
└── Redis (local/Docker)
```

### Docker

```
docker-compose
├── bo27 (FastAPI app)
├── mongodb (MongoDB 7.0)
├── redis (Redis 7)
└── localstack (S3 testing)
```

### Production

```
AWS Infrastructure
├── ECS/EC2 (Application)
├── DocumentDB/MongoDB Atlas
├── ElastiCache (Redis)
├── S3 (Content storage)
└── CloudWatch (Logging)
```
