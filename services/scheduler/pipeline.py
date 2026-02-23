"""
Content Pipeline Executor
Executes scheduled content generation pipelines
"""
from datetime import datetime
from typing import Any

from core.database import Database, get_database
from core.exceptions import SchedulerError
from core.logging import get_logger
from models.schedules import Schedule, PipelineConfig
from models.requests import KeywordInput
from services.content_generator import ContentGeneratorService

logger = get_logger(__name__)


class ContentPipeline:
    """
    Executes a content generation pipeline.
    Orchestrates content creation based on schedule configuration.
    """

    def __init__(
        self,
        schedule: Schedule,
        db: Database | None = None,
        content_service: ContentGeneratorService | None = None,
    ) -> None:
        self.schedule = schedule
        self.config = schedule.pipeline
        self._db = db
        self._content_service = content_service

    async def _get_db(self) -> Database:
        if self._db is None:
            self._db = await get_database()
        return self._db

    async def _get_content_service(self) -> ContentGeneratorService:
        if self._content_service is None:
            db = await self._get_db()
            self._content_service = ContentGeneratorService(db)
        return self._content_service

    async def execute(self) -> dict[str, Any]:
        """
        Execute the content pipeline.

        Returns:
            Dictionary containing execution results
        """
        logger.info(
            "Starting pipeline execution",
            schedule_id=self.schedule.id,
            pipeline_name=self.config.name,
        )

        result: dict[str, Any] = {
            "schedule_id": self.schedule.id,
            "pipeline_name": self.config.name,
            "started_at": datetime.utcnow().isoformat(),
            "completed_at": None,
            "success": False,
            "articles_generated": 0,
            "images_generated": 0,
            "videos_generated": 0,
            "audio_generated": 0,
            "deployed": 0,
            "errors": [],
            "content_ids": [],
        }

        try:
            # Get keywords for this run
            keywords_list = await self._get_keywords()
            if not keywords_list:
                raise SchedulerError("No keywords available for pipeline")

            content_service = await self._get_content_service()

            # Generate content for each keyword
            for i, keyword_input in enumerate(keywords_list[:self.config.articles_per_run]):
                logger.info(
                    "Processing keyword",
                    keyword=keyword_input.primary,
                    index=i + 1,
                    total=min(len(keywords_list), self.config.articles_per_run),
                )

                try:
                    bundle = await content_service.generate_content_bundle(
                        keywords=keyword_input,
                        generate_article="article" in self.config.content_types,
                        generate_images="image" in self.config.content_types,
                        image_count=self.config.images_per_article,
                        generate_video=self.config.generate_video,
                        generate_audio=self.config.generate_audio,
                        tone=self.config.article_tone,
                        section_count=self.config.article_sections,
                        llm_model=self.config.llm_model,
                        image_model=self.config.image_model,
                        image_width=self.config.image_width,
                        image_height=self.config.image_height,
                    )

                    # Track results
                    if bundle.get("article"):
                        result["articles_generated"] += 1
                        result["content_ids"].append(bundle["article"].get("id"))

                    result["images_generated"] += len(bundle.get("images", []))
                    for img in bundle.get("images", []):
                        if img.get("id"):
                            result["content_ids"].append(img["id"])

                    if bundle.get("video"):
                        result["videos_generated"] += 1
                        result["content_ids"].append(bundle["video"].get("id"))

                    if bundle.get("audio"):
                        result["audio_generated"] += 1
                        result["content_ids"].append(bundle["audio"].get("id"))

                except Exception as e:
                    error_msg = f"Failed to generate content for '{keyword_input.primary}': {e}"
                    logger.error(error_msg)
                    result["errors"].append(error_msg)

            # Auto-deploy if configured
            if self.config.auto_deploy and self.config.deploy_targets:
                try:
                    deployed = await self._deploy_content(result["content_ids"])
                    result["deployed"] = deployed
                except Exception as e:
                    error_msg = f"Deployment failed: {e}"
                    logger.error(error_msg)
                    result["errors"].append(error_msg)

            result["success"] = len(result["errors"]) == 0
            result["completed_at"] = datetime.utcnow().isoformat()

            logger.info(
                "Pipeline execution completed",
                schedule_id=self.schedule.id,
                success=result["success"],
                articles=result["articles_generated"],
                images=result["images_generated"],
                errors=len(result["errors"]),
            )

        except Exception as e:
            result["errors"].append(str(e))
            result["completed_at"] = datetime.utcnow().isoformat()
            logger.error("Pipeline execution failed", error=str(e))

        return result

    async def _get_keywords(self) -> list[KeywordInput]:
        """Get keywords for content generation based on config"""
        keywords_list = []

        if self.config.keywords_source == "static":
            # Use statically configured keywords
            for keyword in self.config.keywords:
                keywords_list.append(
                    KeywordInput(primary=keyword, secondary=[], long_tail=[], tags=[])
                )

        elif self.config.keywords_source == "mongodb":
            # Fetch keywords from MongoDB collection
            db = await self._get_db()
            if self.config.keywords_collection:
                collection = db.db[self.config.keywords_collection]
                cursor = collection.find({"active": True}).limit(50)
                async for doc in cursor:
                    keywords_list.append(
                        KeywordInput(
                            primary=doc.get("keyword", ""),
                            secondary=doc.get("secondary", []),
                            long_tail=doc.get("long_tail", []),
                            tags=doc.get("tags", []),
                        )
                    )

        elif self.config.keywords_source == "api":
            # Could integrate with keyword research APIs
            # For now, fall back to static keywords
            for keyword in self.config.keywords:
                keywords_list.append(
                    KeywordInput(primary=keyword, secondary=[], long_tail=[], tags=[])
                )

        return keywords_list

    async def _deploy_content(self, content_ids: list[str]) -> int:
        """Deploy generated content to configured targets"""
        # Import deployment service here to avoid circular imports
        from services.deployment import DeploymentService

        db = await self._get_db()
        deployment_service = DeploymentService(db)

        deployed_count = 0
        for target in self.config.deploy_targets:
            try:
                result = await deployment_service.deploy(
                    content_ids=content_ids,
                    target=target,
                )
                deployed_count += result.get("deployed_count", 0)
            except Exception as e:
                logger.error(f"Deployment to {target} failed: {e}")

        return deployed_count


async def run_pipeline(schedule_id: str) -> dict[str, Any]:
    """
    Entry point for scheduled pipeline execution.

    Args:
        schedule_id: ID of the schedule to execute

    Returns:
        Pipeline execution result
    """
    db = await get_database()
    schedule_doc = await db.get_schedule(schedule_id)

    if not schedule_doc:
        raise SchedulerError(f"Schedule not found: {schedule_id}")

    schedule = Schedule(**schedule_doc)
    pipeline = ContentPipeline(schedule, db)
    result = await pipeline.execute()

    # Update schedule with run results
    from .triggers import create_trigger
    trigger = create_trigger(
        frequency=schedule.frequency,
        cron_expression=schedule.cron_expression,
        run_at=schedule.run_at,
        day_of_week=schedule.day_of_week,
        day_of_month=schedule.day_of_month,
        timezone=schedule.timezone,
    )
    next_run = trigger.get_next_fire_time(None, datetime.utcnow())

    await db.update_schedule_run(
        schedule_id=schedule_id,
        success=result["success"],
        next_run_at=next_run,
    )

    return result
