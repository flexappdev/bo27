"""
BO27 Data Models
Pydantic models for content, jobs, schedules, and API requests/responses
"""
from .content import (
    ContentType,
    ContentStatus,
    ContentItem,
    ArticleContent,
    ImageContent,
    VideoContent,
    AudioContent,
)
from .jobs import Job, JobStatus, JobResult
from .schedules import Schedule, ScheduleFrequency, PipelineConfig
from .requests import (
    GenerateContentRequest,
    KeywordInput,
    ScheduleRequest,
    DeploymentRequest,
)
from .responses import (
    ContentResponse,
    JobResponse,
    ScheduleResponse,
    DeploymentResponse,
    PipelineStatusResponse,
)

__all__ = [
    # Content models
    "ContentType",
    "ContentStatus",
    "ContentItem",
    "ArticleContent",
    "ImageContent",
    "VideoContent",
    "AudioContent",
    # Job models
    "Job",
    "JobStatus",
    "JobResult",
    # Schedule models
    "Schedule",
    "ScheduleFrequency",
    "PipelineConfig",
    # Request models
    "GenerateContentRequest",
    "KeywordInput",
    "ScheduleRequest",
    "DeploymentRequest",
    # Response models
    "ContentResponse",
    "JobResponse",
    "ScheduleResponse",
    "DeploymentResponse",
    "PipelineStatusResponse",
]
