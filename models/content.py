"""
Content data models for BO27
"""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ContentType(str, Enum):
    """Types of content that can be generated"""
    ARTICLE = "article"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


class ContentStatus(str, Enum):
    """Content lifecycle status"""
    DRAFT = "draft"
    GENERATING = "generating"
    GENERATED = "generated"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    PUBLISHED = "published"
    ARCHIVED = "archived"
    FAILED = "failed"


class ContentItem(BaseModel):
    """Base content item model"""
    id: str | None = Field(default=None, alias="_id")
    content_type: ContentType
    status: ContentStatus = ContentStatus.DRAFT
    keywords: list[str] = Field(default_factory=list)
    title: str | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_url: str | None = None
    asset_url: str | None = None
    local_path: str | None = None
    job_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    published_at: datetime | None = None

    class Config:
        populate_by_name = True


class ArticleContent(ContentItem):
    """Article-specific content model"""
    content_type: ContentType = ContentType.ARTICLE
    intro: str | None = None
    sections: list[dict[str, str]] = Field(default_factory=list)
    cta: str | None = None
    word_count: int = 0
    reading_time_minutes: int = 0
    wiki_source: str | None = None
    llm_model: str | None = None


class ImageContent(ContentItem):
    """Image-specific content model"""
    content_type: ContentType = ContentType.IMAGE
    prompt: str | None = None
    negative_prompt: str | None = None
    width: int = 1024
    height: int = 1024
    model: str | None = None
    seed: int | None = None
    steps: int | None = None


class VideoContent(ContentItem):
    """Video-specific content model"""
    content_type: ContentType = ContentType.VIDEO
    prompt: str | None = None
    duration_seconds: int = 5
    width: int = 864
    height: int = 480
    model: str | None = None
    frame_image_url: str | None = None
    fps: int = 24


class AudioContent(ContentItem):
    """Audio-specific content model"""
    content_type: ContentType = ContentType.AUDIO
    prompt: str | None = None
    text_to_speech: str | None = None
    duration_seconds: int = 30
    format: str = "mp3"
    model: str | None = None
    voice_id: str | None = None
