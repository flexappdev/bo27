"""
Schedule and pipeline configuration models for BO27
"""
from datetime import datetime, time
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ScheduleFrequency(str, Enum):
    """Frequency of scheduled tasks"""
    ONCE = "once"
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CRON = "cron"


class PipelineConfig(BaseModel):
    """Configuration for a content generation pipeline"""
    name: str
    description: str | None = None
    enabled: bool = True

    # Content generation settings
    content_types: list[str] = Field(default_factory=lambda: ["article"])
    keywords_source: str = Field(default="static", description="static, mongodb, api")
    keywords: list[str] = Field(default_factory=list)
    keywords_collection: str | None = None

    # Generation parameters
    articles_per_run: int = Field(default=1, ge=1, le=50)
    images_per_article: int = Field(default=1, ge=0, le=10)
    generate_video: bool = False
    generate_audio: bool = False

    # LLM settings
    llm_model: str | None = None
    article_tone: str = Field(default="professional")
    article_sections: int = Field(default=5, ge=1, le=20)

    # Image settings
    image_model: str | None = None
    image_width: int = 1024
    image_height: int = 1024

    # Deployment settings
    auto_deploy: bool = False
    deploy_targets: list[str] = Field(default_factory=list)

    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)


class Schedule(BaseModel):
    """Schedule model for automated content pipelines"""
    id: str | None = Field(default=None, alias="_id")
    name: str
    description: str | None = None
    enabled: bool = True

    # Frequency configuration
    frequency: ScheduleFrequency = ScheduleFrequency.DAILY
    cron_expression: str | None = Field(
        default=None,
        description="Cron expression for CRON frequency (e.g., '0 9 * * *')"
    )
    run_at: time | None = Field(
        default=None,
        description="Time of day to run for DAILY/WEEKLY/MONTHLY"
    )
    day_of_week: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Day of week for WEEKLY (0=Monday)"
    )
    day_of_month: int | None = Field(
        default=None,
        ge=1,
        le=31,
        description="Day of month for MONTHLY"
    )
    timezone: str = Field(default="UTC")

    # Pipeline configuration
    pipeline: PipelineConfig

    # Execution tracking
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    run_count: int = 0
    success_count: int = 0
    failure_count: int = 0

    # Job tracking
    current_job_id: str | None = None

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
