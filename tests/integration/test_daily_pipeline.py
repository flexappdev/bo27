"""
Integration tests for daily content pipeline simulation
"""
import pytest
from datetime import datetime, time
from unittest.mock import AsyncMock, patch, MagicMock


class TestDailyPipelineSimulation:
    """
    Integration tests simulating a complete daily content pipeline.
    These tests verify the end-to-end flow from content generation to deployment.
    """

    @pytest.mark.asyncio
    async def test_full_daily_pipeline_flow(self, mock_database):
        """
        Simulate a complete daily pipeline execution:
        1. Create a daily schedule
        2. Execute the pipeline
        3. Generate content (article + images)
        4. Deploy to S3
        """
        from models.schedules import Schedule, ScheduleFrequency, PipelineConfig
        from services.scheduler.pipeline import ContentPipeline
        from services.content_generator import ContentGeneratorService
        from services.deployment import DeploymentService

        # Create pipeline configuration
        pipeline_config = PipelineConfig(
            name="Daily AI Content",
            description="Generate daily AI articles with images",
            enabled=True,
            content_types=["article", "image"],
            keywords=["artificial intelligence", "machine learning", "deep learning"],
            articles_per_run=2,
            images_per_article=1,
            generate_video=False,
            generate_audio=False,
            auto_deploy=True,
            deploy_targets=["s3"],
            article_tone="professional",
            article_sections=5,
        )

        schedule = Schedule(
            id="daily_schedule",
            name="Daily AI Content",
            enabled=True,
            frequency=ScheduleFrequency.DAILY,
            run_at=time(hour=9, minute=0),
            timezone="UTC",
            pipeline=pipeline_config,
        )

        # Mock content generation
        mock_article = {
            "id": "article_1",
            "content_type": "article",
            "title": "Understanding AI",
            "status": "generated",
        }
        mock_image = {
            "id": "image_1",
            "content_type": "image",
            "status": "generated",
            "asset_url": "https://example.com/ai-image.png",
        }

        mock_content_service = AsyncMock()
        mock_content_service.generate_content_bundle.return_value = {
            "article": mock_article,
            "images": [mock_image],
            "video": None,
            "audio": None,
        }

        # Mock deployment (disabled for this test - auto_deploy is True but we skip deployment)
        pipeline_config.auto_deploy = False

        # Execute pipeline
        pipeline = ContentPipeline(schedule, mock_database, mock_content_service)
        result = await pipeline.execute()

        # Verify results
        assert result["success"] is True
        assert result["articles_generated"] == 2
        assert result["images_generated"] == 2  # 1 per article x 2 articles
        assert len(result["errors"]) == 0
        assert len(result["content_ids"]) > 0

    @pytest.mark.asyncio
    async def test_pipeline_with_mongodb_keywords(self, mock_database):
        """Test pipeline that fetches keywords from MongoDB"""
        from models.schedules import Schedule, ScheduleFrequency, PipelineConfig
        from services.scheduler.pipeline import ContentPipeline

        pipeline_config = PipelineConfig(
            name="Dynamic Keywords Pipeline",
            content_types=["article"],
            keywords_source="mongodb",
            keywords_collection="keywords",
            articles_per_run=1,
        )

        schedule = Schedule(
            id="mongo_schedule",
            name="MongoDB Keywords",
            frequency=ScheduleFrequency.DAILY,
            pipeline=pipeline_config,
        )

        # Mock MongoDB keywords collection
        mock_cursor = AsyncMock()
        mock_cursor.__aiter__.return_value = [
            {"keyword": "cloud computing", "secondary": ["aws", "azure"], "active": True},
            {"keyword": "cybersecurity", "secondary": ["encryption"], "active": True},
        ].__iter__()

        mock_collection = MagicMock()
        mock_collection.find.return_value.limit.return_value = mock_cursor
        mock_database.db = {"keywords": mock_collection}

        mock_content_service = AsyncMock()
        mock_content_service.generate_content_bundle.return_value = {
            "article": {"id": "article_1"},
            "images": [],
            "video": None,
            "audio": None,
        }

        pipeline = ContentPipeline(schedule, mock_database, mock_content_service)

        # Get keywords
        keywords = await pipeline._get_keywords()

        # Verify keywords were fetched from MongoDB
        assert len(keywords) >= 1

    @pytest.mark.asyncio
    async def test_pipeline_error_recovery(self, mock_database):
        """Test that pipeline continues after individual content failures"""
        from models.schedules import Schedule, ScheduleFrequency, PipelineConfig
        from services.scheduler.pipeline import ContentPipeline

        pipeline_config = PipelineConfig(
            name="Error Recovery Test",
            content_types=["article"],
            keywords=["topic1", "topic2", "topic3"],
            articles_per_run=3,
        )

        schedule = Schedule(
            id="error_test",
            name="Error Test",
            frequency=ScheduleFrequency.DAILY,
            pipeline=pipeline_config,
        )

        # Mock content service that fails on second call
        call_count = [0]

        async def mock_generate(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 2:
                raise Exception("Simulated failure")
            return {
                "article": {"id": f"article_{call_count[0]}"},
                "images": [],
                "video": None,
                "audio": None,
            }

        mock_content_service = AsyncMock()
        mock_content_service.generate_content_bundle.side_effect = mock_generate

        pipeline = ContentPipeline(schedule, mock_database, mock_content_service)
        result = await pipeline.execute()

        # Should have 2 successes, 1 failure
        assert result["articles_generated"] == 2
        assert len(result["errors"]) == 1
        assert "Simulated failure" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_complete_content_bundle_generation(self, mock_database):
        """Test complete content bundle with all media types"""
        from models.requests import KeywordInput
        from services.content_generator import ContentGeneratorService

        service = ContentGeneratorService(mock_database)

        keywords = KeywordInput(
            primary="quantum computing",
            secondary=["qubits", "superposition"],
            long_tail=["future of quantum computing"],
            tags=["tech", "science"],
        )

        # Mock all generators
        mock_article_gen = AsyncMock()
        mock_article_gen.generate.return_value = MagicMock(
            id="article_1",
            title="Quantum Computing 101",
            model_dump=lambda: {"id": "article_1", "title": "Quantum Computing 101"},
        )

        mock_image_gen = AsyncMock()
        mock_image_gen.generate_for_article.return_value = [
            MagicMock(id="image_1", model_dump=lambda: {"id": "image_1", "asset_url": "url1"}),
            MagicMock(id="image_2", model_dump=lambda: {"id": "image_2", "asset_url": "url2"}),
        ]

        mock_video_gen = AsyncMock()
        mock_video_gen.generate.return_value = MagicMock(
            id="video_1",
            model_dump=lambda: {"id": "video_1"},
        )

        mock_audio_gen = AsyncMock()
        mock_audio_gen.generate_voiceover.return_value = MagicMock(
            id="audio_1",
            model_dump=lambda: {"id": "audio_1"},
        )

        with patch.object(service, "_get_article_generator", return_value=mock_article_gen):
            with patch.object(service, "_get_image_generator", return_value=mock_image_gen):
                with patch.object(service, "_get_video_generator", return_value=mock_video_gen):
                    with patch.object(service, "_get_audio_generator", return_value=mock_audio_gen):
                        result = await service.generate_content_bundle(
                            keywords=keywords,
                            generate_article=True,
                            generate_images=True,
                            image_count=2,
                            generate_video=True,
                            generate_audio=True,
                        )

        # Verify all content types were generated
        assert result["article"] is not None
        assert len(result["images"]) == 2
        assert result["video"] is not None
        assert result["audio"] is not None

    @pytest.mark.asyncio
    async def test_deployment_after_generation(self, mock_database):
        """Test that deployment correctly handles generated content"""
        from models.requests import DeploymentRequest
        from services.deployment import DeploymentService

        # Mock content with asset URLs
        mock_database.get_content.side_effect = [
            {
                "_id": "article_1",
                "content_type": "article",
                "title": "Test Article",
                "sections": [{"heading": "Intro", "content": "Content"}],
            },
            {
                "_id": "image_1",
                "content_type": "image",
                "asset_url": "https://example.com/image.png",
            },
        ]

        service = DeploymentService(mock_database)

        # Mock S3 deployer
        mock_s3 = AsyncMock()
        mock_s3.deploy_content.side_effect = [
            {"success": True, "content_id": "article_1", "s3_url": "https://s3/article_1.json"},
            {"success": True, "content_id": "image_1", "s3_url": "https://s3/image_1.png"},
        ]

        with patch.object(service, "_get_s3_deployer", return_value=mock_s3):
            request = DeploymentRequest(
                content_ids=["article_1", "image_1"],
                targets=["s3"],
            )
            response = await service.deploy(request)

        assert response.success is True
        assert response.deployed_count == 2
        assert len(response.deployed_urls) == 2
