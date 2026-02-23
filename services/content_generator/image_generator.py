"""
Image Generation Module
Generates images from prompts using Runware API
"""
import uuid
from datetime import datetime
from typing import Any

from core.database import Database
from core.exceptions import ContentGenerationError
from core.logging import get_logger
from models.content import ImageContent, ContentStatus
from models.jobs import Job, JobStatus

from .clients import RunwareClient

logger = get_logger(__name__)


class ImageGenerator:
    """
    Generates images from prompts using Runware.
    Tracks async jobs and handles webhooks.
    """

    def __init__(self, db: Database) -> None:
        self.db = db
        self.runware_client = RunwareClient()

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        width: int = 1024,
        height: int = 1024,
        negative_prompt: str | None = None,
        seed: int | None = None,
        webhook_url: str | None = None,
        keywords: list[str] | None = None,
    ) -> ImageContent:
        """
        Submit image generation request.

        Args:
            prompt: Image generation prompt
            model: Runware model ID
            width: Image width
            height: Image height
            negative_prompt: Negative prompt for exclusions
            seed: Seed for reproducibility
            webhook_url: URL for completion callback
            keywords: Associated keywords for tagging

        Returns:
            ImageContent object with job tracking info
        """
        logger.info(
            "Generating image",
            prompt=prompt[:100],
            model=model,
            dimensions=f"{width}x{height}",
        )

        # Submit to Runware
        try:
            result = await self.runware_client.create_image(
                prompt=prompt,
                model=model,
                width=width,
                height=height,
                negative_prompt=negative_prompt,
                seed=seed,
                webhook_url=webhook_url,
            )
        except Exception as e:
            raise ContentGenerationError(f"Image generation request failed: {e}")

        task_uuid = result["task_uuid"]

        # Create content record
        image = ImageContent(
            content_type="image",
            status=ContentStatus.GENERATING,
            keywords=keywords or [],
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            model=model,
            seed=seed,
            metadata={"runware_response": result.get("response")},
        )

        # Save content to database
        image_dict = image.model_dump(by_alias=True, exclude_none=True)
        content_id = await self.db.save_content(image_dict)
        image.id = content_id

        # Create job record for tracking
        job = Job(
            task_uuid=task_uuid,
            content_id=content_id,
            job_type="generate_image",
            status=JobStatus.QUEUED,
            prompt=prompt,
            model=model,
            parameters={
                "width": width,
                "height": height,
                "negative_prompt": negative_prompt,
                "seed": seed,
            },
            webhook_url=webhook_url,
        )
        job_dict = job.model_dump(by_alias=True, exclude_none=True)
        job_id = await self.db.save_job(job_dict)
        image.job_id = job_id

        # Update content with job reference
        await self.db.save_content({"_id": content_id, "job_id": job_id})

        logger.info(
            "Image generation submitted",
            content_id=content_id,
            job_id=job_id,
            task_uuid=task_uuid,
        )

        return image

    async def handle_webhook(
        self,
        task_uuid: str,
        status: str,
        image_url: str | None = None,
        error_message: str | None = None,
        cost: float | None = None,
    ) -> bool:
        """
        Handle Runware webhook callback.

        Args:
            task_uuid: Runware task UUID
            status: Task status (success, error)
            image_url: Generated image URL
            error_message: Error message if failed
            cost: Generation cost

        Returns:
            True if webhook was processed successfully
        """
        logger.info("Processing image webhook", task_uuid=task_uuid, status=status)

        # Find the job
        job = await self.db.get_job_by_task_uuid(task_uuid)
        if not job:
            logger.warning("Job not found for webhook", task_uuid=task_uuid)
            return False

        # Update job status
        job_status = JobStatus.SUCCESS if status == "success" else JobStatus.FAILED
        result = {
            "success": status == "success",
            "output_url": image_url,
            "error_message": error_message,
            "cost": cost,
        }
        await self.db.update_job_status(task_uuid, job_status.value, result)

        # Update content status
        if job.get("content_id"):
            content_status = (
                ContentStatus.GENERATED if status == "success" else ContentStatus.FAILED
            )
            update_data = {
                "_id": job["content_id"],
                "status": content_status.value,
                "updated_at": datetime.utcnow(),
            }
            if image_url:
                update_data["asset_url"] = image_url
            await self.db.save_content(update_data)

        logger.info(
            "Image webhook processed",
            task_uuid=task_uuid,
            content_id=job.get("content_id"),
            success=status == "success",
        )

        return True

    async def generate_for_article(
        self,
        article_title: str,
        article_keywords: list[str],
        count: int = 1,
        **kwargs: Any,
    ) -> list[ImageContent]:
        """
        Generate images to accompany an article.

        Args:
            article_title: Article title for prompt generation
            article_keywords: Keywords for context
            count: Number of images to generate
            **kwargs: Additional parameters for image generation

        Returns:
            List of ImageContent objects
        """
        images = []
        base_prompt = f"Professional illustration for article: {article_title}"
        if article_keywords:
            base_prompt += f". Keywords: {', '.join(article_keywords[:3])}"

        for i in range(count):
            prompt = f"{base_prompt}. Image {i + 1} of {count}."
            try:
                image = await self.generate(
                    prompt=prompt,
                    keywords=article_keywords,
                    **kwargs,
                )
                images.append(image)
            except ContentGenerationError as e:
                logger.error(
                    "Failed to generate article image",
                    image_index=i,
                    error=str(e),
                )

        return images
