"""
API response models for BO27
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ContentResponse(BaseModel):
    """Response for content operations"""
    success: bool
    content_id: str | None = None
    content_type: str | None = None
    status: str | None = None
    title: str | None = None
    asset_url: str | None = None
    job_id: str | None = None
    message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    """Response for job operations"""
    success: bool
    job_id: str | None = None
    task_uuid: str | None = None
    status: str | None = None
    progress: float | None = None
    result_url: str | None = None
    error_message: str | None = None
    estimated_completion: datetime | None = None


class ScheduleResponse(BaseModel):
    """Response for schedule operations"""
    success: bool
    schedule_id: str | None = None
    name: str | None = None
    enabled: bool = True
    frequency: str | None = None
    next_run_at: datetime | None = None
    message: str | None = None


class DeploymentResponse(BaseModel):
    """Response for deployment operations"""
    success: bool
    deployed_count: int = 0
    failed_count: int = 0
    targets_completed: list[str] = Field(default_factory=list)
    targets_failed: list[str] = Field(default_factory=list)
    deployed_urls: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    message: str | None = None


class PipelineStatusResponse(BaseModel):
    """Response for pipeline status queries"""
    pipeline_name: str
    status: str
    is_running: bool = False
    current_step: str | None = None
    progress_percent: float = 0.0
    items_generated: int = 0
    items_total: int = 0
    items_deployed: int = 0
    errors: list[str] = Field(default_factory=list)
    started_at: datetime | None = None
    estimated_completion: datetime | None = None
