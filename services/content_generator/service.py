"""
Content Generator Service
Main orchestrator for all content generation operations
"""
from typing import Any

from core.database import Database, get_database
from core.exceptions import ContentGenerationError
from core.logging import get_logger
from models.content import ContentItem, ContentType
from models.requests import GenerateContentRequest, KeywordInput

from .article_generator import ArticleGenerator
from .image_generator import ImageGenerator
from .video_generator import VideoGenerator
from .audio_generator import AudioGenerator

logger = get_logger(__name__)


class ContentGeneratorService:
    """
    Main service for content generation.
    Orchestrates article, image, video, and audio generators.
    """

    def __init__(self, db: Database | None = None) -> None:
        self._db = db
        self._article_generator: ArticleGenerator | None = None
        self._image_generator: ImageGenerator | None = None
        self._video_generator: VideoGenerator | None = None
        self._audio_generator: AudioGenerator | None = None

    async def _get_db(self) -> Database:
        """Get database instance"""
        if self._db is None:
            self._db = await get_database()
        return self._db

    async def _get_article_generator(self) -> ArticleGenerator:
        """Get article generator instance"""
        if self._article_generator is None:
            db = await self._get_db()
            self._article_generator = ArticleGenerator(db)
        return self._article_generator

    async def _get_image_generator(self) -> ImageGenerator:
        """Get image generator instance"""
        if self._image_generator is None:
            db = await self._get_db()
            self._image_generator = ImageGenerator(db)
        return self._image_generator

    async def _get_video_generator(self) -> VideoGenerator:
        """Get video generator instance"""
        if self._video_generator is None:
            db = await self._get_db()
            self._video_generator = VideoGenerator(db)
        return self._video_generator

    async def _get_audio_generator(self) -> AudioGenerator:
        """Get audio generator instance"""
        if self._audio_generator is None:
            db = await self._get_db()
            self._audio_generator = AudioGenerator(db)
        return self._audio_generator

    async def generate(self, request: GenerateContentRequest) -> ContentItem:
        """
        Generate content based on request type.

        Args:
            request: Generation request with type and parameters

        Returns:
            Generated ContentItem
        """
        logger.info(
            "Processing content generation request",
            content_type=request.content_type,
            primary_keyword=request.keywords.primary,
        )

        if request.content_type == ContentType.ARTICLE:
            return await self.generate_article(request)
        elif request.content_type == ContentType.IMAGE:
            return await self.generate_image(request)
        elif request.content_type == ContentType.VIDEO:
            return await self.generate_video(request)
        elif request.content_type == ContentType.AUDIO:
            return await self.generate_audio(request)
        else:
            raise ContentGenerationError(f"Unknown content type: {request.content_type}")

    async def generate_article(self, request: GenerateContentRequest) -> ContentItem:
        """Generate an article from keywords"""
        generator = await self._get_article_generator()
        return await generator.generate(
            keywords=request.keywords,
            tone=request.tone,
            section_count=request.section_count,
            model=request.llm_model,
        )

    async def generate_image(self, request: GenerateContentRequest) -> ContentItem:
        """Generate an image from prompt"""
        if not request.image_prompt:
            # Generate prompt from keywords
            prompt = self._build_image_prompt(request.keywords)
        else:
            prompt = request.image_prompt

        generator = await self._get_image_generator()
        return await generator.generate(
            prompt=prompt,
            model=request.image_model,
            width=request.image_width,
            height=request.image_height,
            negative_prompt=request.negative_prompt,
            webhook_url=request.webhook_url,
            keywords=[request.keywords.primary] + request.keywords.secondary,
        )

    async def generate_video(self, request: GenerateContentRequest) -> ContentItem:
        """Generate a video from prompt"""
        if not request.video_prompt:
            prompt = self._build_video_prompt(request.keywords)
        else:
            prompt = request.video_prompt

        generator = await self._get_video_generator()
        return await generator.generate(
            prompt=prompt,
            model=request.video_model,
            duration=request.video_duration,
            frame_image_url=request.frame_image_url,
            webhook_url=request.webhook_url,
            keywords=[request.keywords.primary] + request.keywords.secondary,
        )

    async def generate_audio(self, request: GenerateContentRequest) -> ContentItem:
        """Generate audio from prompt or text"""
        generator = await self._get_audio_generator()
        return await generator.generate(
            prompt=request.audio_prompt,
            text_to_speech=request.text_to_speech,
            model=request.audio_model,
            voice_id=request.voice_id,
            webhook_url=request.webhook_url,
            keywords=[request.keywords.primary] + request.keywords.secondary,
        )

    async def generate_content_bundle(
        self,
        keywords: KeywordInput,
        generate_article: bool = True,
        generate_images: bool = True,
        image_count: int = 1,
        generate_video: bool = False,
        generate_audio: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Generate a complete content bundle for a topic.

        Args:
            keywords: Input keywords
            generate_article: Whether to generate article
            generate_images: Whether to generate images
            image_count: Number of images to generate
            generate_video: Whether to generate video
            generate_audio: Whether to generate voiceover

        Returns:
            Dictionary containing all generated content
        """
        logger.info(
            "Generating content bundle",
            primary_keyword=keywords.primary,
            article=generate_article,
            images=generate_images,
            video=generate_video,
            audio=generate_audio,
        )

        result: dict[str, Any] = {
            "keywords": keywords.model_dump(),
            "article": None,
            "images": [],
            "video": None,
            "audio": None,
        }

        # Generate article first (used for images/audio context)
        article = None
        if generate_article:
            generator = await self._get_article_generator()
            article = await generator.generate(
                keywords=keywords,
                tone=kwargs.get("tone", "professional"),
                section_count=kwargs.get("section_count", 5),
                model=kwargs.get("llm_model"),
            )
            result["article"] = article.model_dump()

        # Generate images
        if generate_images and image_count > 0:
            img_generator = await self._get_image_generator()
            if article:
                images = await img_generator.generate_for_article(
                    article_title=article.title or keywords.primary,
                    article_keywords=[keywords.primary] + keywords.secondary,
                    count=image_count,
                    model=kwargs.get("image_model"),
                    width=kwargs.get("image_width", 1024),
                    height=kwargs.get("image_height", 1024),
                    webhook_url=kwargs.get("webhook_url"),
                )
            else:
                images = []
                for i in range(image_count):
                    prompt = self._build_image_prompt(keywords)
                    image = await img_generator.generate(
                        prompt=prompt,
                        keywords=[keywords.primary] + keywords.secondary,
                        **{k: v for k, v in kwargs.items() if k.startswith("image_")},
                    )
                    images.append(image)
            result["images"] = [img.model_dump() for img in images]

        # Generate video (if images available, use first as frame)
        if generate_video:
            vid_generator = await self._get_video_generator()
            frame_url = None
            if result["images"] and result["images"][0].get("asset_url"):
                frame_url = result["images"][0]["asset_url"]

            video = await vid_generator.generate(
                prompt=self._build_video_prompt(keywords),
                frame_image_url=frame_url,
                keywords=[keywords.primary] + keywords.secondary,
                model=kwargs.get("video_model"),
                duration=kwargs.get("video_duration", 5),
                webhook_url=kwargs.get("webhook_url"),
            )
            result["video"] = video.model_dump()

        # Generate voiceover from article
        if generate_audio and article:
            audio_generator = await self._get_audio_generator()
            audio = await audio_generator.generate_voiceover(
                article_content_id=article.id,
                voice_id=kwargs.get("voice_id"),
                webhook_url=kwargs.get("webhook_url"),
            )
            result["audio"] = audio.model_dump()

        logger.info(
            "Content bundle generated",
            primary_keyword=keywords.primary,
            article_id=article.id if article else None,
            image_count=len(result["images"]),
            has_video=result["video"] is not None,
            has_audio=result["audio"] is not None,
        )

        return result

    def _build_image_prompt(self, keywords: KeywordInput) -> str:
        """Build image prompt from keywords"""
        prompt = f"Professional, high-quality image about {keywords.primary}"
        if keywords.secondary:
            prompt += f", featuring {', '.join(keywords.secondary[:2])}"
        return prompt

    def _build_video_prompt(self, keywords: KeywordInput) -> str:
        """Build video prompt from keywords"""
        prompt = f"Cinematic video about {keywords.primary}"
        if keywords.secondary:
            prompt += f", showcasing {', '.join(keywords.secondary[:2])}"
        return prompt

    async def handle_webhook(
        self,
        task_uuid: str,
        task_type: str,
        status: str,
        asset_url: str | None = None,
        error_message: str | None = None,
        cost: float | None = None,
    ) -> bool:
        """
        Route webhook to appropriate generator.

        Args:
            task_uuid: Task UUID from external service
            task_type: Type of task (image, video, audio)
            status: Task status
            asset_url: Generated asset URL
            error_message: Error message if failed
            cost: Generation cost

        Returns:
            True if webhook processed successfully
        """
        if task_type == "image":
            generator = await self._get_image_generator()
            return await generator.handle_webhook(
                task_uuid, status, image_url=asset_url,
                error_message=error_message, cost=cost,
            )
        elif task_type == "video":
            generator = await self._get_video_generator()
            return await generator.handle_webhook(
                task_uuid, status, video_url=asset_url,
                error_message=error_message, cost=cost,
            )
        elif task_type == "audio":
            generator = await self._get_audio_generator()
            return await generator.handle_webhook(
                task_uuid, status, audio_url=asset_url,
                error_message=error_message, cost=cost,
            )
        else:
            logger.warning("Unknown task type in webhook", task_type=task_type)
            return False
