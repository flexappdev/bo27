"""
BO27 Configuration Settings
Centralized configuration management using Pydantic Settings
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """MongoDB connection settings"""
    model_config = SettingsConfigDict(env_prefix="MONGO_")

    uri: str = Field(default="mongodb://localhost:27017", description="MongoDB connection URI")
    db_name: str = Field(default="BO27DB", alias="MONGO_DB")
    content_collection: str = Field(default="content")
    jobs_collection: str = Field(default="jobs")
    schedules_collection: str = Field(default="schedules")


class RunwareSettings(BaseSettings):
    """Runware API settings for content generation"""
    model_config = SettingsConfigDict(env_prefix="RUNWARE_")

    api_key: SecretStr = Field(default=SecretStr(""), description="Runware API key")
    api_base: str = Field(default="https://api.runware.ai/v1")
    default_image_model: str = Field(default="runware:101@1")
    default_video_model: str = Field(default="bytedance:2@2")
    default_audio_model: str = Field(default="elevenlabs:1@1")
    webhook_url: str = Field(default="")


class OpenRouterSettings(BaseSettings):
    """OpenRouter LLM API settings"""
    model_config = SettingsConfigDict(env_prefix="OPENROUTER_")

    api_key: SecretStr = Field(default=SecretStr(""), description="OpenRouter API key")
    api_base: str = Field(default="https://openrouter.ai/api/v1")
    default_model: str = Field(default="anthropic/claude-3-haiku")


class S3Settings(BaseSettings):
    """AWS S3 deployment settings"""
    model_config = SettingsConfigDict(env_prefix="S3_")

    bucket_name: str = Field(default="bo27-content")
    access_key: SecretStr = Field(default=SecretStr(""))
    secret_key: SecretStr = Field(default=SecretStr(""))
    region: str = Field(default="us-east-1")
    endpoint_url: str | None = Field(default=None, description="Custom S3 endpoint for testing")


class EC2Settings(BaseSettings):
    """AWS EC2 deployment settings"""
    model_config = SettingsConfigDict(env_prefix="EC2_")

    instance_id: str = Field(default="")
    ssh_key_path: str = Field(default="~/.ssh/id_rsa")
    deploy_user: str = Field(default="ubuntu")
    deploy_path: str = Field(default="/var/www/content")


class SchedulerSettings(BaseSettings):
    """APScheduler settings"""
    model_config = SettingsConfigDict(env_prefix="SCHEDULER_")

    timezone: str = Field(default="UTC")
    job_store: Literal["memory", "mongodb", "redis"] = Field(default="memory")
    redis_url: str = Field(default="redis://localhost:6379/0")
    max_instances: int = Field(default=3)
    coalesce: bool = Field(default=True)


class AppSettings(BaseSettings):
    """Main application settings"""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="BO27")
    app_version: str = Field(default="1.0.0")
    debug: bool = Field(default=False)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=2727)
    log_level: str = Field(default="INFO")

    # Nested settings
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    runware: RunwareSettings = Field(default_factory=RunwareSettings)
    openrouter: OpenRouterSettings = Field(default_factory=OpenRouterSettings)
    s3: S3Settings = Field(default_factory=S3Settings)
    ec2: EC2Settings = Field(default_factory=EC2Settings)
    scheduler: SchedulerSettings = Field(default_factory=SchedulerSettings)


@lru_cache
def get_settings() -> AppSettings:
    """Get cached application settings"""
    return AppSettings()


settings = get_settings()
