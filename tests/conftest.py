"""
Pytest configuration and fixtures for BO27 tests
"""
import asyncio
from datetime import datetime
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

# Override settings before importing app
import os
os.environ["MONGO_URI"] = "mongodb://localhost:27017"
os.environ["MONGO_DB"] = "BO27_TEST"
os.environ["RUNWARE_API_KEY"] = "test_key"
os.environ["OPENROUTER_API_KEY"] = "test_key"
os.environ["S3_ACCESS_KEY"] = "test_key"
os.environ["S3_SECRET_KEY"] = "test_secret"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def mock_database():
    """Mock database for testing"""
    mock_db = AsyncMock()
    mock_db.is_connected = True

    # Mock collections
    mock_db.content = AsyncMock()
    mock_db.jobs = AsyncMock()
    mock_db.schedules = AsyncMock()

    # Mock repository methods
    mock_db.save_content = AsyncMock(return_value="test_content_id")
    mock_db.get_content = AsyncMock(return_value={
        "_id": "test_content_id",
        "content_type": "article",
        "status": "generated",
        "title": "Test Article",
        "keywords": ["test"],
    })
    mock_db.list_content = AsyncMock(return_value=[])

    mock_db.save_job = AsyncMock(return_value="test_job_id")
    mock_db.get_job = AsyncMock(return_value=None)
    mock_db.get_job_by_task_uuid = AsyncMock(return_value=None)
    mock_db.update_job_status = AsyncMock(return_value=True)

    mock_db.save_schedule = AsyncMock(return_value="test_schedule_id")
    mock_db.get_schedule = AsyncMock(return_value=None)
    mock_db.list_active_schedules = AsyncMock(return_value=[])
    mock_db.update_schedule_run = AsyncMock(return_value=True)

    return mock_db


@pytest.fixture
def mock_runware_client():
    """Mock Runware client for testing"""
    mock_client = AsyncMock()
    mock_client.create_image = AsyncMock(return_value={
        "task_uuid": "test_task_uuid",
        "response": {"status": "queued"},
    })
    mock_client.create_video = AsyncMock(return_value={
        "task_uuid": "test_task_uuid",
        "response": {"status": "queued"},
    })
    mock_client.create_audio = AsyncMock(return_value={
        "task_uuid": "test_task_uuid",
        "response": {"status": "queued"},
    })
    mock_client.get_balance = AsyncMock(return_value={"balance": 100.0})
    return mock_client


@pytest.fixture
def mock_openrouter_client():
    """Mock OpenRouter client for testing"""
    mock_client = AsyncMock()
    mock_client.chat_completion = AsyncMock(return_value={
        "choices": [{
            "message": {
                "content": '{"title": "Test Article", "tagline": "Test", "description": "Test description", "intro": "Test intro", "tags": ["#test"], "sections": [{"heading": "Section 1", "content": "Content 1"}], "cta": "Test CTA"}'
            }
        }]
    })
    mock_client.generate_article_content = AsyncMock(return_value={
        "title": "Test Article",
        "tagline": "Test Tagline",
        "description": "Test description for SEO",
        "intro": "Test introduction paragraph",
        "tags": ["#test", "#article"],
        "sections": [
            {"heading": "Section 1", "content": "Section 1 content"},
            {"heading": "Section 2", "content": "Section 2 content"},
        ],
        "cta": "Test call to action",
    })
    return mock_client


@pytest.fixture
def sample_keywords():
    """Sample keywords input for testing"""
    from models.requests import KeywordInput
    return KeywordInput(
        primary="artificial intelligence",
        secondary=["machine learning", "deep learning"],
        long_tail=["how AI is changing the world"],
        tags=["tech", "AI"],
    )


@pytest.fixture
def sample_generate_request(sample_keywords):
    """Sample content generation request"""
    from models.requests import GenerateContentRequest
    from models.content import ContentType
    return GenerateContentRequest(
        content_type=ContentType.ARTICLE,
        keywords=sample_keywords,
        tone="professional",
        section_count=5,
    )


@pytest.fixture
def sample_schedule_request():
    """Sample schedule creation request"""
    from models.requests import ScheduleRequest
    return ScheduleRequest(
        name="Daily AI Content",
        description="Generate daily AI articles",
        enabled=True,
        frequency="daily",
        run_at_hour=9,
        run_at_minute=0,
        timezone="UTC",
        content_types=["article"],
        keywords=["artificial intelligence", "machine learning"],
        articles_per_run=1,
        images_per_article=1,
        auto_deploy=False,
    )


@pytest.fixture
def sample_deployment_request():
    """Sample deployment request"""
    from models.requests import DeploymentRequest
    return DeploymentRequest(
        content_ids=["test_content_id"],
        targets=["s3"],
        s3_prefix="content/",
        s3_acl="public-read",
        dry_run=False,
    )


@pytest.fixture
async def test_client():
    """Create test client for API testing"""
    from main import app

    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
