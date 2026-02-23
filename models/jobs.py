"""
Job tracking models for BO27
"""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Job execution status"""
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class JobResult(BaseModel):
    """Result of a completed job"""
    success: bool
    output_url: str | None = None
    local_path: str | None = None
    error_message: str | None = None
    cost: float | None = None
    processing_time_ms: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Job(BaseModel):
    """Job model for tracking async content generation tasks"""
    id: str | None = Field(default=None, alias="_id")
    task_uuid: str = Field(description="External task UUID (e.g., from Runware)")
    content_id: str | None = Field(default=None, description="Associated content item ID")
    job_type: str = Field(description="Type of job: generate_image, generate_video, etc.")
    status: JobStatus = JobStatus.PENDING
    priority: int = Field(default=0, ge=0, le=10)

    # Input parameters
    prompt: str | None = None
    model: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)

    # Result tracking
    result: JobResult | None = None
    attempts: int = 0
    max_attempts: int = 3

    # Webhook handling
    webhook_url: str | None = None
    webhook_received: bool = False

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None

    class Config:
        populate_by_name = True
