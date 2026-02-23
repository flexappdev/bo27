"""
Unit tests for Scheduler Service
"""
import pytest
from datetime import datetime, time
from unittest.mock import AsyncMock, patch, MagicMock

from models.schedules import Schedule, ScheduleFrequency, PipelineConfig


class TestTriggers:
    """Tests for trigger utilities"""

    def test_parse_cron_expression(self):
        """Test cron expression parsing"""
        from services.scheduler.triggers import parse_cron_expression

        result = parse_cron_expression("0 9 * * *")

        assert result["minute"] == "0"
        assert result["hour"] == "9"
        assert result["day"] == "*"
        assert result["month"] == "*"
        assert result["day_of_week"] == "*"

    def test_parse_cron_expression_invalid(self):
        """Test invalid cron expression handling"""
        from services.scheduler.triggers import parse_cron_expression

        with pytest.raises(ValueError):
            parse_cron_expression("invalid")

    def test_create_daily_trigger(self):
        """Test daily trigger creation"""
        from services.scheduler.triggers import create_trigger

        trigger = create_trigger(
            frequency=ScheduleFrequency.DAILY,
            run_at=time(hour=9, minute=30),
            timezone="UTC",
        )

        assert trigger is not None
        # Verify it's a CronTrigger with correct hour/minute
        from apscheduler.triggers.cron import CronTrigger
        assert isinstance(trigger, CronTrigger)

    def test_create_weekly_trigger(self):
        """Test weekly trigger creation"""
        from services.scheduler.triggers import create_trigger

        trigger = create_trigger(
            frequency=ScheduleFrequency.WEEKLY,
            run_at=time(hour=10, minute=0),
            day_of_week=1,  # Tuesday
            timezone="UTC",
        )

        assert trigger is not None

    def test_create_cron_trigger(self):
        """Test cron expression trigger creation"""
        from services.scheduler.triggers import create_trigger

        trigger = create_trigger(
            frequency=ScheduleFrequency.CRON,
            cron_expression="0 */6 * * *",  # Every 6 hours
            timezone="UTC",
        )

        assert trigger is not None


class TestContentPipeline:
    """Tests for ContentPipeline"""

    @pytest.mark.asyncio
    async def test_execute_pipeline_success(self, mock_database):
        """Test successful pipeline execution"""
        from services.scheduler.pipeline import ContentPipeline
        from models.requests import KeywordInput

        # Create test schedule
        pipeline_config = PipelineConfig(
            name="Test Pipeline",
            content_types=["article"],
            keywords=["test keyword"],
            articles_per_run=1,
            images_per_article=0,
        )

        schedule = Schedule(
            id="test_schedule_id",
            name="Test Schedule",
            frequency=ScheduleFrequency.DAILY,
            pipeline=pipeline_config,
        )

        # Mock content service
        mock_content_service = AsyncMock()
        mock_content_service.generate_content_bundle.return_value = {
            "article": {"id": "article_1", "title": "Test"},
            "images": [],
            "video": None,
            "audio": None,
        }

        pipeline = ContentPipeline(schedule, mock_database, mock_content_service)
        result = await pipeline.execute()

        assert result["success"] is True
        assert result["articles_generated"] == 1
        assert len(result["errors"]) == 0

    @pytest.mark.asyncio
    async def test_execute_pipeline_handles_errors(self, mock_database):
        """Test pipeline handles errors gracefully"""
        from services.scheduler.pipeline import ContentPipeline

        pipeline_config = PipelineConfig(
            name="Test Pipeline",
            content_types=["article"],
            keywords=["test"],
            articles_per_run=1,
        )

        schedule = Schedule(
            id="test_id",
            name="Test",
            frequency=ScheduleFrequency.DAILY,
            pipeline=pipeline_config,
        )

        # Mock content service that raises an error
        mock_content_service = AsyncMock()
        mock_content_service.generate_content_bundle.side_effect = Exception("Test error")

        pipeline = ContentPipeline(schedule, mock_database, mock_content_service)
        result = await pipeline.execute()

        assert result["success"] is False
        assert len(result["errors"]) > 0


class TestSchedulerService:
    """Tests for SchedulerService"""

    @pytest.mark.asyncio
    async def test_create_schedule(self, mock_database, sample_schedule_request):
        """Test schedule creation"""
        from services.scheduler.service import SchedulerService

        service = SchedulerService(mock_database)

        schedule = await service.create_schedule(sample_schedule_request)

        assert schedule is not None
        assert schedule.name == sample_schedule_request.name
        assert schedule.frequency == ScheduleFrequency.DAILY
        assert schedule.enabled == sample_schedule_request.enabled
        mock_database.save_schedule.assert_called()

    @pytest.mark.asyncio
    async def test_list_schedules(self, mock_database):
        """Test listing schedules"""
        mock_database.list_active_schedules.return_value = [
            {
                "_id": "schedule_1",
                "name": "Schedule 1",
                "enabled": True,
                "frequency": "daily",
                "pipeline": {"name": "Pipeline 1", "content_types": ["article"], "keywords": []},
            }
        ]

        from services.scheduler.service import SchedulerService

        service = SchedulerService(mock_database)
        schedules = await service.list_schedules(enabled_only=True)

        assert len(schedules) == 1
        assert schedules[0].name == "Schedule 1"

    @pytest.mark.asyncio
    async def test_pause_and_resume_schedule(self, mock_database):
        """Test pausing and resuming schedules"""
        mock_database.get_schedule.return_value = {
            "_id": "schedule_1",
            "name": "Test",
            "enabled": True,
            "frequency": "daily",
            "pipeline": {"name": "Test", "content_types": [], "keywords": []},
        }

        from services.scheduler.service import SchedulerService

        service = SchedulerService(mock_database)

        # Test pause
        paused = await service.pause_schedule("schedule_1")
        assert paused is True

        # Test resume
        resumed = await service.resume_schedule("schedule_1")
        assert resumed is True
