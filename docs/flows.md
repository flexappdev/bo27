# BO27 - Flow Documentation

## Content Generation Flows

### Article Generation Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    Article Generation                            │
└─────────────────────────────────────────────────────────────────┘

POST /api/v1/content/generate
        │
        ▼
┌───────────────────┐
│ Validate Request  │
│ - content_type    │
│ - keywords        │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ ArticleGenerator  │
│ .generate()       │
└────────┬──────────┘
         │
         ├──────────────────────────────┐
         │                              │
         ▼                              ▼
┌───────────────────┐         ┌───────────────────┐
│ Wikipedia Search  │         │ Construct Prompt  │
│ (optional)        │         │ - keywords        │
└────────┬──────────┘         │ - tone            │
         │                    │ - section_count   │
         └──────────┬─────────┴───────────────────┘
                    │
                    ▼
         ┌───────────────────┐
         │ OpenRouterClient  │
         │ .generate_text()  │
         └────────┬──────────┘
                  │
                  ▼
         ┌───────────────────┐
         │ Parse LLM Output  │
         │ - title           │
         │ - intro           │
         │ - sections[]      │
         │ - cta             │
         └────────┬──────────┘
                  │
                  ▼
         ┌───────────────────┐
         │ Save to MongoDB   │
         │ (content)         │
         └────────┬──────────┘
                  │
                  ▼
         ┌───────────────────┐
         │ Return Response   │
         │ - content_id      │
         │ - status          │
         └───────────────────┘
```

### Image Generation Flow (Async)

```
┌─────────────────────────────────────────────────────────────────┐
│                    Image Generation (Async)                      │
└─────────────────────────────────────────────────────────────────┘

POST /api/v1/content/generate
        │
        ▼
┌───────────────────┐
│ ImageGenerator    │
│ .generate()       │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Create Content    │
│ status: generating│
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Create Job        │
│ status: pending   │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ RunwareClient     │
│ .generate_image() │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Submit to API     │
│ Receive task_uuid │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Update Job        │
│ status: queued    │
│ task_uuid: xxx    │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Return Response   │
│ - job_id          │
│ - content_id      │
└───────────────────┘


         ... Time Passes ...


POST /api/v1/webhooks/runware
        │
        ▼
┌───────────────────┐
│ Lookup Job by     │
│ task_uuid         │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Update Job        │
│ status: success   │
│ result.url: xxx   │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Update Content    │
│ status: generated │
│ asset_url: xxx    │
└───────────────────┘
```

---

## Pipeline Execution Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    Scheduled Pipeline Execution                  │
└─────────────────────────────────────────────────────────────────┘

APScheduler Trigger
        │
        ▼
┌───────────────────┐
│ Load Schedule     │
│ from MongoDB      │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Pipeline.execute()│
└────────┬──────────┘
         │
         ├─────────────────────────────────────────────┐
         │                                             │
         ▼                                             │
┌───────────────────┐                                  │
│ Generate Article  │                                  │
│ (sync)            │                                  │
└────────┬──────────┘                                  │
         │                                             │
         ▼                                             │
┌───────────────────┐                                  │
│ Generate Images   │                                  │
│ (async jobs)      │                                  │
└────────┬──────────┘                                  │
         │                                             │
         ▼                                             │
┌───────────────────┐                                  │
│ Generate Video    │  (if include_video)              │
│ (async job)       │                                  │
└────────┬──────────┘                                  │
         │                                             │
         ▼                                             │
┌───────────────────┐                                  │
│ Generate Audio    │  (if include_audio)              │
│ (async job)       │                                  │
└────────┬──────────┘                                  │
         │                                             │
         │◄────────────────────────────────────────────┘
         │
         ▼
┌───────────────────┐
│ Wait for Jobs     │  (optional: if auto_deploy)
│ (poll/timeout)    │
└────────┬──────────┘
         │
         ▼
┌───────────────────────────────┐
│ auto_deploy?                  │
├───────────────────────────────┤
│  YES                   NO     │
│   │                     │     │
│   ▼                     ▼     │
│ Deploy           Skip Deploy  │
│ Service                       │
└────────┬─────────────┬────────┘
         │             │
         └──────┬──────┘
                │
                ▼
       ┌───────────────────┐
       │ Update Schedule   │
       │ - last_run_at     │
       │ - run_count++     │
       │ - success/fail++  │
       │ - next_run_at     │
       └───────────────────┘
```

---

## Deployment Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    Content Deployment                            │
└─────────────────────────────────────────────────────────────────┘

POST /api/v1/deploy
        │
        ▼
┌───────────────────┐
│ Validate Request  │
│ - content_ids     │
│ - targets         │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ Load Content      │
│ from MongoDB      │
└────────┬──────────┘
         │
         ▼
    ┌────┴────┐
    │ Targets │
    └────┬────┘
         │
    ┌────┴────────────────┐
    │                     │
    ▼                     ▼
┌─────────┐         ┌─────────┐
│   S3    │         │   EC2   │
│ Target? │         │ Target? │
└────┬────┘         └────┬────┘
     │                   │
     ▼                   ▼
┌─────────────┐    ┌─────────────┐
│ S3Deployer  │    │ EC2Deployer │
│ .deploy()   │    │ .deploy()   │
└──────┬──────┘    └──────┬──────┘
       │                  │
       ▼                  ▼
┌─────────────┐    ┌─────────────┐
│ Upload to   │    │ SSH/SCP to  │
│ S3 Bucket   │    │ EC2 Instance│
└──────┬──────┘    └──────┬──────┘
       │                  │
       └────────┬─────────┘
                │
                ▼
       ┌───────────────────┐
       │ Update Content    │
       │ - deployed: true  │
       │ - deploy_urls     │
       └────────┬──────────┘
                │
                ▼
       ┌───────────────────┐
       │ Return Response   │
       │ - deployed_count  │
       │ - urls            │
       └───────────────────┘
```

---

## Job State Machine

```
                    ┌─────────┐
                    │ PENDING │
                    └────┬────┘
                         │
                         ▼
                    ┌─────────┐
        ┌──────────│ QUEUED  │
        │          └────┬────┘
        │               │
        │               ▼
        │          ┌────────────┐
        │          │ PROCESSING │
        │          └─────┬──────┘
        │                │
        │         ┌──────┴──────┐
        │         │             │
        │         ▼             ▼
        │    ┌─────────┐   ┌─────────┐
        │    │ SUCCESS │   │ FAILED  │
        │    └─────────┘   └────┬────┘
        │                       │
        │                       ▼
        │                  ┌──────────┐
        │                  │ RETRYING │──────┐
        │                  └────┬─────┘      │
        │                       │            │
        │                       └────────────┤
        │                                    │
        │         ┌───────────────────────────┘
        │         │
        │         ▼
        │    ┌─────────┐
        └───►│CANCELLED│
             └─────────┘
```

---

## Content State Machine

```
     ┌───────┐
     │ DRAFT │
     └───┬───┘
         │
         ▼
   ┌────────────┐
   │ GENERATING │
   └──────┬─────┘
          │
    ┌─────┴─────┐
    │           │
    ▼           ▼
┌─────────┐ ┌────────┐
│GENERATED│ │ FAILED │
└────┬────┘ └────────┘
     │
     ▼
┌──────────┐
│REVIEWING │ (planned)
└────┬─────┘
     │
     ▼
┌──────────┐
│ APPROVED │ (planned)
└────┬─────┘
     │
     ▼
┌──────────┐
│PUBLISHED │
└────┬─────┘
     │
     ▼
┌──────────┐
│ ARCHIVED │
└──────────┘
```
