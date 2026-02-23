"""
Unit tests for Content Generator Service
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from models.content import ContentType, ContentStatus
from models.requests import GenerateContentRequest, KeywordInput


class TestArticleGenerator:
    """Tests for ArticleGenerator"""

    @pytest.mark.asyncio
    async def test_generate_article_success(self, mock_database, mock_openrouter_client):
        """Test successful article generation"""
        with patch("services.content_generator.article_generator.OpenRouterClient") as mock_client_class:
            mock_client_class.return_value = mock_openrouter_client

            from services.content_generator.article_generator import ArticleGenerator

            generator = ArticleGenerator(mock_database)
            keywords = KeywordInput(
                primary="test topic",
                secondary=["keyword1", "keyword2"],
                long_tail=[],
                tags=["tag1"],
            )

            # Mock Wikipedia fetch
            with patch.object(generator, "_fetch_wikipedia_context", return_value=None):
                article = await generator.generate(
                    keywords=keywords,
                    tone="professional",
                    section_count=3,
                )

            assert article is not None
            assert article.content_type == ContentType.ARTICLE
            assert article.status == ContentStatus.GENERATED
            assert article.title == "Test Article"
            assert len(article.sections) > 0
            mock_database.save_content.assert_called()

    @pytest.mark.asyncio
    async def test_generate_article_with_wikipedia(self, mock_database, mock_openrouter_client):
        """Test article generation with Wikipedia research"""
        with patch("services.content_generator.article_generator.OpenRouterClient") as mock_client_class:
            mock_client_class.return_value = mock_openrouter_client

            from services.content_generator.article_generator import ArticleGenerator

            generator = ArticleGenerator(mock_database)
            keywords = KeywordInput(primary="machine learning", secondary=[], long_tail=[], tags=[])

            wiki_result = {
                "title": "Machine Learning",
                "content": "Machine learning is a subset of AI...",
                "url": "https://en.wikipedia.org/wiki/Machine_learning",
            }

            with patch.object(generator, "_fetch_wikipedia_context", return_value=wiki_result):
                article = await generator.generate(keywords=keywords, include_research=True)

            assert article.wiki_source == wiki_result["url"]

    @pytest.mark.asyncio
    async def test_normalize_content(self, mock_database):
        """Test content normalization"""
        from services.content_generator.article_generator import ArticleGenerator

        generator = ArticleGenerator(mock_database)

        raw_content = {
            "title": "  Test Title  ",
            "tagline": "Test   Tagline",
            "description": "Test description",
            "intro": "Test  **intro**  paragraph",
            "sections": [
                {"heading": "  Section 1  ", "content": "Content 1"},
            ],
            "tags": ["tag1", "#tag2", "  tag3  "],
            "cta": "Test CTA",
        }

        normalized = generator._normalize_content(raw_content)

        assert normalized["title"] == "Test Title"
        assert "**" not in normalized["intro"]
        assert normalized["sections"][0]["heading"] == "Section 1"
        assert all(tag.startswith("#") for tag in normalized["tags"])


class TestImageGenerator:
    """Tests for ImageGenerator"""

    @pytest.mark.asyncio
    async def test_generate_image_success(self, mock_database, mock_runware_client):
        """Test successful image generation"""
        with patch("services.content_generator.image_generator.RunwareClient") as mock_client_class:
            mock_client_class.return_value = mock_runware_client

            from services.content_generator.image_generator import ImageGenerator

            generator = ImageGenerator(mock_database)

            image = await generator.generate(
                prompt="A beautiful sunset over mountains",
                width=1024,
                height=1024,
            )

            assert image is not None
            assert image.content_type == ContentType.IMAGE
            assert image.status == ContentStatus.GENERATING
            assert image.prompt == "A beautiful sunset over mountains"
            assert image.width == 1024
            assert image.height == 1024
            mock_runware_client.create_image.assert_called_once()
            mock_database.save_content.assert_called()
            mock_database.save_job.assert_called()

    @pytest.mark.asyncio
    async def test_handle_webhook_success(self, mock_database, mock_runware_client):
        """Test webhook handling for successful image generation"""
        mock_database.get_job_by_task_uuid.return_value = {
            "_id": "job_id",
            "task_uuid": "test_uuid",
            "content_id": "content_id",
            "status": "queued",
        }

        with patch("services.content_generator.image_generator.RunwareClient") as mock_client_class:
            mock_client_class.return_value = mock_runware_client

            from services.content_generator.image_generator import ImageGenerator

            generator = ImageGenerator(mock_database)

            result = await generator.handle_webhook(
                task_uuid="test_uuid",
                status="success",
                image_url="https://example.com/image.png",
                cost=0.01,
            )

            assert result is True
            mock_database.update_job_status.assert_called()


class TestContentGeneratorService:
    """Tests for main ContentGeneratorService"""

    @pytest.mark.asyncio
    async def test_generate_delegates_to_correct_generator(
        self, mock_database, sample_generate_request
    ):
        """Test that generate() delegates to the correct generator based on content type"""
        from services.content_generator.service import ContentGeneratorService

        service = ContentGeneratorService(mock_database)

        # Mock the article generator
        mock_article = AsyncMock()
        mock_article.content_type = ContentType.ARTICLE
        mock_article.status = ContentStatus.GENERATED
        mock_article.id = "test_id"

        with patch.object(service, "generate_article", return_value=mock_article):
            result = await service.generate(sample_generate_request)
            assert result.content_type == ContentType.ARTICLE

    @pytest.mark.asyncio
    async def test_generate_content_bundle(self, mock_database, sample_keywords):
        """Test content bundle generation"""
        from services.content_generator.service import ContentGeneratorService

        service = ContentGeneratorService(mock_database)

        # Create mock content items
        mock_article = MagicMock()
        mock_article.id = "article_id"
        mock_article.title = "Test Article"
        mock_article.model_dump.return_value = {"id": "article_id", "title": "Test Article"}

        mock_image = MagicMock()
        mock_image.id = "image_id"
        mock_image.model_dump.return_value = {"id": "image_id"}

        with patch.object(service, "_get_article_generator") as mock_get_article:
            mock_gen = AsyncMock()
            mock_gen.generate.return_value = mock_article
            mock_get_article.return_value = mock_gen

            with patch.object(service, "_get_image_generator") as mock_get_image:
                mock_img_gen = AsyncMock()
                mock_img_gen.generate_for_article.return_value = [mock_image]
                mock_get_image.return_value = mock_img_gen

                result = await service.generate_content_bundle(
                    keywords=sample_keywords,
                    generate_article=True,
                    generate_images=True,
                    image_count=1,
                    generate_video=False,
                    generate_audio=False,
                )

        assert result["article"] is not None
        assert len(result["images"]) == 1
