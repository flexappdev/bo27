# BO27 - Automated Daily Content Pipeline

Modular AI content generation system with scheduling and deployment capabilities.

**Version:** 1.0.0 | **Port:** 2727 | **Stack:** FastAPI + MongoDB + Redis

---

## Table of Contents

1. [Product](#1-product)
2. [UX](#2-ux)
3. [Tech](#3-tech)
4. [Flow](#4-flow)
5. [Prod](#5-prod)

---

## 1. Product

### Overview

BO27 is an automated content pipeline that generates articles, images, videos, and audio from keywords using AI services (OpenRouter LLM + Runware media generation), schedules content pipelines, and deploys to AWS S3/EC2.

### Documentation

| Document | Description |
|----------|-------------|
| [PRD](docs/prd.md) | Product Requirements Document |
| [Roadmap](docs/roadmap.md) | Development roadmap and milestones |
| [Backlog](docs/backlog.md) | Feature backlog and priorities |

### Key Features

- **Multi-Format Content**: Articles, images, videos, audio from keywords
- **Scheduled Pipelines**: Daily/weekly/monthly/cron automation
- **Deployment**: Automated S3 and EC2 publishing
- **Async Processing**: Webhook-based job completion
- **Full REST API**: Complete API for all operations

---

## 2. UX

### User Flow Documentation

| Document | Description |
|----------|-------------|
| [UX Overview](docs/ux.md) | User flows and interaction patterns |

### Pages & Routes

| Page | App Route | Page Template | API Endpoint | Nav Item |
|------|-----------|---------------|--------------|----------|
| Health Check | `GET /health` | - | `/health` | - |
| Generate Content | - | - | `POST /api/v1/content/generate` | Content > Generate |
| Generate Bundle | - | - | `POST /api/v1/content/bundle` | Content > Bundle |
| Get Content | - | - | `GET /api/v1/content/{content_id}` | Content > View |
| List Content | - | - | `GET /api/v1/content` | Content > List |
| Create Schedule | - | - | `POST /api/v1/schedules` | Schedules > Create |
| List Schedules | - | - | `GET /api/v1/schedules` | Schedules > List |
| Get Schedule | - | - | `GET /api/v1/schedules/{schedule_id}` | Schedules > View |
| Run Schedule | - | - | `POST /api/v1/schedules/{schedule_id}/run` | Schedules > Run |
| Pause Schedule | - | - | `POST /api/v1/schedules/{schedule_id}/pause` | Schedules > Pause |
| Resume Schedule | - | - | `POST /api/v1/schedules/{schedule_id}/resume` | Schedules > Resume |
| Delete Schedule | - | - | `DELETE /api/v1/schedules/{schedule_id}` | Schedules > Delete |
| Scheduler Status | - | - | `GET /api/v1/scheduler/status` | Schedules > Status |
| Deploy Content | - | - | `POST /api/v1/deploy` | Deploy > Deploy |
| Deployment Status | - | - | `GET /api/v1/deploy/status/{content_id}` | Deploy > Status |
| Rollback Deploy | - | - | `POST /api/v1/deploy/rollback/{content_id}` | Deploy > Rollback |
| Get Job | - | - | `GET /api/v1/jobs/{job_id}` | Jobs > View |
| Get Job by Task | - | - | `GET /api/v1/jobs/task/{task_uuid}` | Jobs > Task |
| Runware Webhook | - | - | `POST /api/v1/webhooks/runware` | - |

> **Note:** BO27 is currently an API-only service. Page templates can be added for a web UI.

---

## 3. Tech

### Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Framework | FastAPI | 0.115.0+ |
| Server | Uvicorn | 0.30.0+ |
| Database | MongoDB | 7.0 |
| Cache/Queue | Redis | 7 |
| Scheduler | APScheduler | 3.10.0 |
| LLM API | OpenRouter (Claude Haiku) | - |
| Media API | Runware | - |
| Cloud | AWS S3 + EC2 | - |

### Architecture Documentation

| Document | Description |
|----------|-------------|
| [Architecture](docs/architecture.md) | System architecture and design |
| [API Reference](docs/api.md) | Complete API documentation |
| [Database Schema](docs/database.md) | MongoDB collections and models |

### Directory Structure

```
bo27/
├── main.py                    # FastAPI entry point
├── config/
│   └── settings.py            # Pydantic Settings configuration
├── core/
│   ├── database.py            # Async MongoDB wrapper
│   ├── logging.py             # Structured logging
│   └── exceptions.py          # Custom exceptions
├── models/
│   ├── content.py             # Content type models
│   ├── jobs.py                # Job tracking models
│   ├── requests.py            # API request models
│   ├── responses.py           # API response models
│   └── schedules.py           # Schedule configuration
├── services/
│   ├── content_generator/     # Content generation
│   │   ├── service.py         # Main orchestrator
│   │   ├── article_generator.py
│   │   ├── image_generator.py
│   │   ├── video_generator.py
│   │   ├── audio_generator.py
│   │   └── clients.py         # External API clients
│   ├── scheduler/             # Pipeline scheduling
│   │   ├── service.py         # APScheduler wrapper
│   │   ├── pipeline.py        # Pipeline executor
│   │   └── triggers.py        # Trigger factory
│   └── deployment/            # Content deployment
│       ├── service.py         # Deployment orchestrator
│       ├── s3_deployer.py     # AWS S3 upload
│       └── ec2_deployer.py    # EC2 SSH/SCP deploy
├── tests/
│   ├── unit/
│   └── integration/
└── docs/
```

---

## 4. Flow

### Content Generation Flow

```
Keywords → ArticleGenerator → LLM (OpenRouter)
                           → ImageGenerator → Runware API → Webhook
                           → VideoGenerator → Runware API → Webhook
                           → AudioGenerator → Runware API → Webhook
                           → MongoDB (content collection)
```

### Pipeline Flow

```
Schedule Trigger → Pipeline Executor → ContentGeneratorService
                                    → DeploymentService
                                    → Update Schedule Stats
```

### Deployment Flow

```
Content ID → DeploymentService → S3Deployer → AWS S3
                              → EC2Deployer → SSH/SCP → EC2 Instance
```

### Flow Documentation

| Document | Description |
|----------|-------------|
| [Flows](docs/flows.md) | Detailed flow diagrams |
| [Jobs](docs/jobs.md) | Job processing documentation |

---

## 5. Prod

### Quick Start

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run application
python main.py
```

### Docker

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f bo27
```

### Environment Variables

See [.env.example](.env.example) for required configuration:
- `RUNWARE_API_KEY` - Runware API key
- `OPENROUTER_API_KEY` - OpenRouter API key
- `MONGODB_URI` - MongoDB connection string
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` - AWS credentials
- `S3_BUCKET_NAME` - S3 bucket for content

### Production Documentation

| Document | Description |
|----------|-------------|
| [Deployment Guide](docs/deployment.md) | Production deployment |
| [Monitoring](docs/monitoring.md) | Logging and monitoring |
| [Troubleshooting](docs/troubleshooting.md) | Common issues |

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=services --cov=core

# Run specific test
pytest tests/unit/test_content_generator.py
```

### Health Check

```bash
curl http://localhost:2727/health
```

---

## API Quick Reference

### Content Generation

```bash
# Generate article
curl -X POST http://localhost:2727/api/v1/content/generate \
  -H "Content-Type: application/json" \
  -d '{"content_type": "article", "keywords": {"primary": "AI trends"}}'

# Generate full bundle
curl -X POST http://localhost:2727/api/v1/content/bundle \
  -H "Content-Type: application/json" \
  -d '{"keywords": {"primary": "machine learning"}, "image_count": 3}'
```

### Scheduling

```bash
# Create daily schedule
curl -X POST http://localhost:2727/api/v1/schedules \
  -H "Content-Type: application/json" \
  -d '{"name": "Daily Content", "frequency": "daily", "run_at": "09:00"}'

# List schedules
curl http://localhost:2727/api/v1/schedules
```

### Deployment

```bash
# Deploy to S3
curl -X POST http://localhost:2727/api/v1/deploy \
  -H "Content-Type: application/json" \
  -d '{"content_ids": ["content-id"], "targets": ["s3"]}'
```

---

## License

Proprietary - All rights reserved
