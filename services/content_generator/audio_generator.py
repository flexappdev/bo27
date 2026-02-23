"""
Audio Generation Module
Generates audio (music, speech) using Runware API
"""
from datetime import datetime
from typing import Any

from core.database import Database
from core.exceptions import ContentGenerationError
from core.logging import get_logger
from models.content import AudioContent, ContentStatus
from models.jobs import Job, JobStatus

from .clients import RunwareClient

logger = get_logger(__name__)


class AudioGenerator:
    """
    Generates audio content using Runware.
    Supports text-to-speech and music generation.
    """

    def __init__(self, db: Database) -> None:
        self.db = db
        self.runware_client = RunwareClient()

    async def generate(
        self,
        prompt: str | None = None,
        text_to_speech: str | None = None,
        model: str | None = None,
        duration: int = 30,
        voice_id: str | None = None,
        webhook_url: str | None = None,
        keywords: list[str] | None = None,
    ) -> AudioContent:
        """
        Submit audio generation request.

        Args:
            prompt: Audio/music generation prompt
            text_to_speech: Text to convert to speech
            model: Runware audio model ID
            duration: Audio duration in seconds
            voice_id: Voice ID for text-to-speech
            webhook_url: URL for completion callback
            keywords: Associated keywords for tagging

        Returns:
            AudioContent object with job tracking info
        """
        if not prompt and not text_to_speech:
            raise ContentGenerationError("Either prompt or text_to_speech is required")

        logger.info(
            "Generating audio",
            has_prompt=bool(prompt),
            has_tts=bool(text_to_speech),
            model=model,
            duration=duration,
        )

        # Submit to Runware
        try:
            result = await self.runware_client.create_audio(
                prompt=prompt,
                text_to_speech=text_to_speech,
                model=model,
                duration=duration,
                voice_id=voice_id,
                webhook_url=webhook_url,
            )
        except Exception as e:
            raise ContentGenerationError(f"Audio generation request failed: {e}")

        task_uuid = result["task_uuid"]

        # Create content record
        audio = AudioContent(
            content_type="audio",
            status=ContentStatus.GENERATING,
            keywords=keywords or [],
            prompt=prompt,
            text_to_speech=text_to_speech,
            duration_seconds=duration,
            model=model,
            voice_id=voice_id,
            metadata={"runware_response": result.get("response")},
        )

        # Save content to database
        audio_dict = audio.model_dump(by_alias=True, exclude_none=True)
        content_id = await self.db.save_content(audio_dict)
        audio.id = content_id

        # Create job record for tracking
        job = Job(
            task_uuid=task_uuid,
            content_id=content_id,
            job_type="generate_audio",
            status=JobStatus.QUEUED,
            prompt=prompt or text_to_speech,
            model=model,
            parameters={
                "duration": duration,
                "voice_id": voice_id,
                "text_to_speech": text_to_speech,
            },
            webhook_url=webhook_url,
        )
        job_dict = job.model_dump(by_alias=True, exclude_none=True)
        job_id = await self.db.save_job(job_dict)
        audio.job_id = job_id

        # Update content with job reference
        await self.db.save_content({"_id": content_id, "job_id": job_id})

        logger.info(
            "Audio generation submitted",
            content_id=content_id,
            job_id=job_id,
            task_uuid=task_uuid,
        )

        return audio

    async def handle_webhook(
        self,
        task_uuid: str,
        status: str,
        audio_url: str | None = None,
        error_message: str | None = None,
        cost: float | None = None,
    ) -> bool:
        """Handle Runware webhook callback for audio generation"""
        logger.info("Processing audio webhook", task_uuid=task_uuid, status=status)

        # Find the job
        job = await self.db.get_job_by_task_uuid(task_uuid)
        if not job:
            logger.warning("Job not found for webhook", task_uuid=task_uuid)
            return False

        # Update job status
        job_status = JobStatus.SUCCESS if status == "success" else JobStatus.FAILED
        result = {
            "success": status == "success",
            "output_url": audio_url,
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
            if audio_url:
                update_data["asset_url"] = audio_url
            await self.db.save_content(update_data)

        logger.info(
            "Audio webhook processed",
            task_uuid=task_uuid,
            content_id=job.get("content_id"),
            success=status == "success",
        )

        return True

    async def generate_voiceover(
        self,
        article_content_id: str,
        voice_id: str | None = None,
        **kwargs: Any,
    ) -> AudioContent:
        """
        Generate voiceover for an article.

        Args:
            article_content_id: ID of the article to narrate
            voice_id: Voice ID for text-to-speech
            **kwargs: Additional parameters

        Returns:
            AudioContent object
        """
        # Fetch article content
        article = await self.db.get_content(article_content_id)
        if not article:
            raise ContentGenerationError(f"Article not found: {article_content_id}")

        # Build narration text from article
        narration_parts = []
        if article.get("title"):
            narration_parts.append(article["title"])
        if article.get("intro"):
            narration_parts.append(article["intro"])

        for section in article.get("sections", []):
            if section.get("heading"):
                narration_parts.append(section["heading"])
            if section.get("content"):
                narration_parts.append(section["content"])

        narration_text = ". ".join(narration_parts)

        return await self.generate(
            text_to_speech=narration_text,
            voice_id=voice_id,
            keywords=article.get("keywords", []),
            **kwargs,
        )
