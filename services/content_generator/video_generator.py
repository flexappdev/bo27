"""
Video Generation Module
Generates videos from prompts using Runware API
"""
from datetime import datetime
from typing import Any

from core.database import Database
from core.exceptions import ContentGenerationError
from core.logging import get_logger
from models.content import VideoContent, ContentStatus
from models.jobs import Job, JobStatus

from .clients import RunwareClient

logger = get_logger(__name__)


class VideoGenerator:
    """
    Generates videos from prompts using Runware.
    Supports text-to-video and image-to-video generation.
    """

    def __init__(self, db: Database) -> None:
        self.db = db
        self.runware_client = RunwareClient()

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        width: int = 864,
        height: int = 480,
        duration: int = 5,
        frame_image_url: str | None = None,
        webhook_url: str | None = None,
        keywords: list[str] | None = None,
    ) -> VideoContent:
        """
        Submit video generation request.

        Args:
            prompt: Video generation prompt
            model: Runware video model ID
            width: Video width
            height: Video height
            duration: Video duration in seconds
            frame_image_url: Optional reference image for image-to-video
            webhook_url: URL for completion callback
            keywords: Associated keywords for tagging

        Returns:
            VideoContent object with job tracking info
        """
        logger.info(
            "Generating video",
            prompt=prompt[:100],
            model=model,
            dimensions=f"{width}x{height}",
            duration=duration,
            has_frame_image=bool(frame_image_url),
        )

        # Submit to Runware
        try:
            result = await self.runware_client.create_video(
                prompt=prompt,
                model=model,
                width=width,
                height=height,
                duration=duration,
                frame_image_url=frame_image_url,
                webhook_url=webhook_url,
            )
        except Exception as e:
            raise ContentGenerationError(f"Video generation request failed: {e}")

        task_uuid = result["task_uuid"]

        # Create content record
        video = VideoContent(
            content_type="video",
            status=ContentStatus.GENERATING,
            keywords=keywords or [],
            prompt=prompt,
            width=width,
            height=height,
            duration_seconds=duration,
            model=model,
            frame_image_url=frame_image_url,
            metadata={"runware_response": result.get("response")},
        )

        # Save content to database
        video_dict = video.model_dump(by_alias=True, exclude_none=True)
        content_id = await self.db.save_content(video_dict)
        video.id = content_id

        # Create job record for tracking
        job = Job(
            task_uuid=task_uuid,
            content_id=content_id,
            job_type="generate_video",
            status=JobStatus.QUEUED,
            prompt=prompt,
            model=model,
            parameters={
                "width": width,
                "height": height,
                "duration": duration,
                "frame_image_url": frame_image_url,
            },
            webhook_url=webhook_url,
        )
        job_dict = job.model_dump(by_alias=True, exclude_none=True)
        job_id = await self.db.save_job(job_dict)
        video.job_id = job_id

        # Update content with job reference
        await self.db.save_content({"_id": content_id, "job_id": job_id})

        logger.info(
            "Video generation submitted",
            content_id=content_id,
            job_id=job_id,
            task_uuid=task_uuid,
        )

        return video

    async def handle_webhook(
        self,
        task_uuid: str,
        status: str,
        video_url: str | None = None,
        error_message: str | None = None,
        cost: float | None = None,
    ) -> bool:
        """Handle Runware webhook callback for video generation"""
        logger.info("Processing video webhook", task_uuid=task_uuid, status=status)

        # Find the job
        job = await self.db.get_job_by_task_uuid(task_uuid)
        if not job:
            logger.warning("Job not found for webhook", task_uuid=task_uuid)
            return False

        # Update job status
        job_status = JobStatus.SUCCESS if status == "success" else JobStatus.FAILED
        result = {
            "success": status == "success",
            "output_url": video_url,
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
            if video_url:
                update_data["asset_url"] = video_url
            await self.db.save_content(update_data)

        logger.info(
            "Video webhook processed",
            task_uuid=task_uuid,
            content_id=job.get("content_id"),
            success=status == "success",
        )

        return True

    async def generate_from_image(
        self,
        image_content_id: str,
        prompt: str | None = None,
        **kwargs: Any,
    ) -> VideoContent:
        """
        Generate video from an existing image.

        Args:
            image_content_id: ID of the source image content
            prompt: Optional video prompt (defaults to image prompt)
            **kwargs: Additional parameters for video generation

        Returns:
            VideoContent object
        """
        # Fetch source image
        image = await self.db.get_content(image_content_id)
        if not image:
            raise ContentGenerationError(f"Image not found: {image_content_id}")

        if not image.get("asset_url"):
            raise ContentGenerationError("Image has no asset URL for video generation")

        video_prompt = prompt or image.get("prompt", "Animate this image")

        return await self.generate(
            prompt=video_prompt,
            frame_image_url=image["asset_url"],
            keywords=image.get("keywords", []),
            **kwargs,
        )
