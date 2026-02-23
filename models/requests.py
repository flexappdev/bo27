"""
API request models for BO27
"""
from typing import Any

from pydantic import BaseModel, Field

from .content import ContentType


class KeywordInput(BaseModel):
    """Input keywords for content generation"""
    primary: str = Field(description="Primary keyword/topic")
    secondary: list[str] = Field(default_factory=list, description="Secondary keywords")
    long_tail: list[str] = Field(default_factory=list, description="Long-tail keyword phrases")
    tags: list[str] = Field(default_factory=list, description="Content tags")


class GenerateContentRequest(BaseModel):
    """Request to generate content"""
    content_type: ContentType
    keywords: KeywordInput

    # Article-specific
    tone: str = Field(default="professional")
    section_count: int = Field(default=5, ge=1, le=20)
    llm_model: str | None = None

    # Image-specific
    image_prompt: str | None = None
    image_model: str | None = None
    image_width: int = 1024
    image_height: int = 1024
    negative_prompt: str | None = None

    # Video-specific
    video_prompt: str | None = None
    video_model: str | None = None
    video_duration: int = Field(default=5, ge=1, le=30)
    frame_image_url: str | None = None

    # Audio-specific
    audio_prompt: str | None = None
    audio_model: str | None = None
    text_to_speech: str | None = None
    voice_id: str | None = None

    # Additional options
    metadata: dict[str, Any] = Field(default_factory=dict)
    webhook_url: str | None = None


class ScheduleRequest(BaseModel):
    """Request to create or update a schedule"""
    name: str
    description: str | None = None
    enabled: bool = True

    # Frequency
    frequency: str = Field(default="daily")
    cron_expression: str | None = None
    run_at_hour: int = Field(default=9, ge=0, le=23)
    run_at_minute: int = Field(default=0, ge=0, le=59)
    day_of_week: int | None = None
    day_of_month: int | None = None
    timezone: str = Field(default="UTC")

    # Pipeline config
    content_types: list[str] = Field(default_factory=lambda: ["article"])
    keywords: list[str] = Field(default_factory=list)
    articles_per_run: int = Field(default=1, ge=1, le=50)
    images_per_article: int = Field(default=1, ge=0, le=10)
    generate_video: bool = False
    generate_audio: bool = False
    auto_deploy: bool = False
    deploy_targets: list[str] = Field(default_factory=list)


class DeploymentRequest(BaseModel):
    """Request to deploy content"""
    content_ids: list[str] = Field(description="IDs of content items to deploy")
    targets: list[str] = Field(
        description="Deployment targets: s3, ec2, cloudfront, etc."
    )

    # S3 options
    s3_prefix: str = Field(default="content/")
    s3_acl: str = Field(default="public-read")

    # EC2 options
    ec2_path: str = Field(default="/var/www/content")
    restart_service: bool = False
    service_name: str | None = None

    # Additional options
    dry_run: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
