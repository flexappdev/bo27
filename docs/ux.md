# BO27 - UX Documentation

## User Flows

### Overview

BO27 is currently an API-only service. This document describes the user flows for interacting with the API and planned UI flows.

---

## Flow 1: Generate Content

### API Flow

```
User Request                    System Response
    │                               │
    ▼                               ▼
POST /api/v1/content/generate  →  Job Created
    │                               │
    │ (poll or webhook)             │
    ▼                               ▼
GET /api/v1/jobs/{job_id}      →  Job Status
    │                               │
    │ (when complete)               │
    ▼                               ▼
GET /api/v1/content/{id}       →  Content Data
```

### User Steps

1. **Prepare Keywords**
   - Define primary keyword
   - Add secondary keywords (optional)
   - Add long-tail keywords (optional)
   - Add tags (optional)

2. **Configure Generation**
   - Select content type (article/image/video/audio)
   - Set generation parameters
   - For images: width, height, prompt, style
   - For articles: tone, section count

3. **Submit Request**
   - POST to `/api/v1/content/generate`
   - Receive job_id for tracking

4. **Track Progress**
   - Poll job status endpoint
   - Or configure webhook for completion

5. **Retrieve Content**
   - GET content by ID when complete
   - Access asset_url for generated media

---

## Flow 2: Generate Content Bundle

### API Flow

```
POST /api/v1/content/bundle
    │
    ▼
Article Generation (sync)
    │
    ▼
Image Jobs Created (async)
    │
    ▼
Video Job Created (async, optional)
    │
    ▼
Audio Job Created (async, optional)
    │
    ▼
Return Bundle Response
    │
    ▼
Webhooks on completion
```

### User Steps

1. **Prepare Bundle Request**
   - Keywords (required)
   - Image count (default: 3)
   - Include video (optional)
   - Include audio (optional)

2. **Submit Bundle Request**
   - POST to `/api/v1/content/bundle`
   - Receive article immediately
   - Receive job IDs for media

3. **Wait for Completion**
   - Media generated asynchronously
   - Webhooks notify on completion

---

## Flow 3: Create Schedule

### API Flow

```
POST /api/v1/schedules
    │
    ▼
Schedule Created & Registered
    │
    ▼
APScheduler Job Added
    │
    ▼
Returns schedule_id + next_run_at
```

### User Steps

1. **Define Schedule**
   - Name and description
   - Frequency: daily/weekly/monthly/cron
   - Run time (for daily: "HH:MM")
   - Timezone

2. **Configure Pipeline**
   - Keywords for generation
   - Content types to generate
   - Deployment targets

3. **Create Schedule**
   - POST to `/api/v1/schedules`
   - Receive schedule_id

4. **Verify**
   - GET schedule to confirm
   - Check next_run_at

---

## Flow 4: Manual Pipeline Execution

### API Flow

```
POST /api/v1/schedules/{id}/run
    │
    ▼
Pipeline Executor Started
    │
    ▼
Content Generated
    │
    ▼
Content Deployed
    │
    ▼
Schedule Stats Updated
```

### User Steps

1. **Select Schedule**
   - GET /api/v1/schedules to list
   - Identify schedule to run

2. **Trigger Execution**
   - POST to `/api/v1/schedules/{id}/run`
   - Pipeline executes immediately

3. **Monitor Progress**
   - Check job status
   - Check deployment status

---

## Flow 5: Deploy Content

### API Flow

```
POST /api/v1/deploy
    │
    ▼
┌─────────────────────────────┐
│  For each target:           │
│  - S3: Upload to bucket     │
│  - EC2: SCP to instance     │
└─────────────────────────────┘
    │
    ▼
Return deployment URLs
```

### User Steps

1. **Select Content**
   - List content to identify IDs
   - Select one or more content IDs

2. **Choose Targets**
   - S3: bucket upload
   - EC2: server deployment
   - Both: parallel deployment

3. **Deploy**
   - POST to `/api/v1/deploy`
   - Receive deployment URLs

4. **Verify**
   - Check deployment status
   - Access deployed content

---

## Flow 6: Rollback Deployment

### API Flow

```
POST /api/v1/deploy/rollback/{content_id}
    │
    ▼
Restore previous version
    │
    ▼
Return rollback status
```

### User Steps

1. **Identify Issue**
   - Content deployment has problems
   - Need to revert

2. **Execute Rollback**
   - POST to rollback endpoint
   - Specify target (s3/ec2)

3. **Verify**
   - Confirm previous version restored

---

## Planned UI Flows

### Dashboard Home
```
┌────────────────────────────────────────────┐
│  BO27 Dashboard                            │
├────────────────────────────────────────────┤
│  [Schedules]  [Content]  [Jobs]  [Deploy]  │
├────────────────────────────────────────────┤
│                                            │
│  Active Schedules: 5                       │
│  Running Jobs: 3                           │
│  Content Today: 12                         │
│                                            │
│  ┌──────────────────────────────────────┐  │
│  │  Recent Activity                     │  │
│  │  • Article generated "AI Trends"     │  │
│  │  • Image completed job-123           │  │
│  │  • Deployed to S3                    │  │
│  └──────────────────────────────────────┘  │
│                                            │
└────────────────────────────────────────────┘
```

### Schedule Management
```
┌────────────────────────────────────────────┐
│  Schedules                    [+ Create]   │
├────────────────────────────────────────────┤
│  Name          Frequency  Next Run  Status │
│  ─────────────────────────────────────────│
│  Daily Tech    Daily      09:00     Active │
│  Weekly Recap  Weekly     Mon 10:00 Active │
│  Monthly Sum   Monthly    1st 08:00 Paused │
│                                            │
│  [Run Now] [Pause] [Edit] [Delete]         │
└────────────────────────────────────────────┘
```

### Content Browser
```
┌────────────────────────────────────────────┐
│  Content                      [+ Generate] │
├────────────────────────────────────────────┤
│  Filter: [All Types ▼] [All Status ▼]      │
├────────────────────────────────────────────┤
│  Title            Type     Status   Date   │
│  ─────────────────────────────────────────│
│  AI Trends 2026   Article  Published 01/26 │
│  Tech Image #1    Image    Generated 01/26 │
│  Intro Video      Video    Processing      │
│                                            │
│  [View] [Deploy] [Delete]                  │
└────────────────────────────────────────────┘
```

---

## Error States

### Generation Failed
- Display error message
- Show retry option
- Link to job details

### Deployment Failed
- Show failed targets
- Display error details
- Offer rollback option

### Schedule Failed
- Mark schedule as failed
- Show last error
- Allow manual retry

---

## Notifications

### Planned Notifications
- Job completion (success/failure)
- Schedule execution results
- Deployment status
- System alerts

### Notification Channels
- Webhook callbacks
- Email (planned)
- Slack integration (planned)
