"""
Scheduler Service
Manages scheduled content pipelines using APScheduler
"""
import asyncio
from datetime import datetime
from typing import Any, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.asyncio import AsyncIOExecutor

from config.settings import settings
from core.database import Database, get_database
from core.exceptions import SchedulerError
from core.logging import get_logger
from models.schedules import Schedule, ScheduleFrequency, PipelineConfig
from models.requests import ScheduleRequest

from .triggers import create_trigger
from .pipeline import run_pipeline

logger = get_logger(__name__)


class SchedulerService:
    """
    Service for managing scheduled content pipelines.
    Uses APScheduler for reliable job scheduling.
    """

    def __init__(self, db: Database | None = None) -> None:
        self._db = db
        self._scheduler: AsyncIOScheduler | None = None
        self._started = False

    async def _get_db(self) -> Database:
        if self._db is None:
            self._db = await get_database()
        return self._db

    def _get_scheduler(self) -> AsyncIOScheduler:
        """Get or create APScheduler instance"""
        if self._scheduler is None:
            jobstores = {"default": MemoryJobStore()}
            executors = {
                "default": AsyncIOExecutor(),
            }
            job_defaults = {
                "coalesce": settings.scheduler.coalesce,
                "max_instances": settings.scheduler.max_instances,
            }

            self._scheduler = AsyncIOScheduler(
                jobstores=jobstores,
                executors=executors,
                job_defaults=job_defaults,
                timezone=settings.scheduler.timezone,
            )

        return self._scheduler

    async def start(self) -> None:
        """Start the scheduler and load active schedules"""
        if self._started:
            return

        scheduler = self._get_scheduler()

        # Load active schedules from database
        db = await self._get_db()
        schedules = await db.list_active_schedules()

        for schedule_doc in schedules:
            try:
                schedule = Schedule(**schedule_doc)
                await self._add_schedule_job(schedule)
            except Exception as e:
                logger.error(
                    "Failed to load schedule",
                    schedule_id=schedule_doc.get("_id"),
                    error=str(e),
                )

        scheduler.start()
        self._started = True
        logger.info("Scheduler started", active_schedules=len(schedules))

    async def stop(self) -> None:
        """Stop the scheduler"""
        if self._scheduler and self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("Scheduler stopped")

    async def create_schedule(self, request: ScheduleRequest) -> Schedule:
        """
        Create a new schedule.

        Args:
            request: Schedule creation request

        Returns:
            Created Schedule object
        """
        # Build pipeline config
        pipeline = PipelineConfig(
            name=request.name,
            description=request.description,
            enabled=request.enabled,
            content_types=request.content_types,
            keywords=request.keywords,
            articles_per_run=request.articles_per_run,
            images_per_article=request.images_per_article,
            generate_video=request.generate_video,
            generate_audio=request.generate_audio,
            auto_deploy=request.auto_deploy,
            deploy_targets=request.deploy_targets,
        )

        # Build run_at time
        from datetime import time
        run_at = time(hour=request.run_at_hour, minute=request.run_at_minute)

        # Create schedule
        schedule = Schedule(
            name=request.name,
            description=request.description,
            enabled=request.enabled,
            frequency=ScheduleFrequency(request.frequency),
            cron_expression=request.cron_expression,
            run_at=run_at,
            day_of_week=request.day_of_week,
            day_of_month=request.day_of_month,
            timezone=request.timezone,
            pipeline=pipeline,
        )

        # Calculate next run time
        trigger = create_trigger(
            frequency=schedule.frequency,
            cron_expression=schedule.cron_expression,
            run_at=schedule.run_at,
            day_of_week=schedule.day_of_week,
            day_of_month=schedule.day_of_month,
            timezone=schedule.timezone,
        )
        schedule.next_run_at = trigger.get_next_fire_time(None, datetime.utcnow())

        # Save to database
        db = await self._get_db()
        schedule_dict = schedule.model_dump(by_alias=True, exclude_none=True)
        schedule_id = await db.save_schedule(schedule_dict)
        schedule.id = schedule_id

        # Add to scheduler if enabled
        if schedule.enabled and self._started:
            await self._add_schedule_job(schedule)

        logger.info(
            "Schedule created",
            schedule_id=schedule_id,
            name=schedule.name,
            frequency=schedule.frequency,
            next_run=schedule.next_run_at,
        )

        return schedule

    async def update_schedule(
        self,
        schedule_id: str,
        updates: dict[str, Any],
    ) -> Schedule | None:
        """Update an existing schedule"""
        db = await self._get_db()
        schedule_doc = await db.get_schedule(schedule_id)

        if not schedule_doc:
            return None

        # Apply updates
        schedule_doc.update(updates)
        schedule_doc["updated_at"] = datetime.utcnow()
        await db.save_schedule(schedule_doc)

        schedule = Schedule(**schedule_doc)

        # Update scheduler job
        if self._started:
            scheduler = self._get_scheduler()
            job_id = f"pipeline_{schedule_id}"

            if scheduler.get_job(job_id):
                scheduler.remove_job(job_id)

            if schedule.enabled:
                await self._add_schedule_job(schedule)

        logger.info("Schedule updated", schedule_id=schedule_id)
        return schedule

    async def delete_schedule(self, schedule_id: str) -> bool:
        """Delete a schedule"""
        db = await self._get_db()

        # Remove from scheduler
        if self._started:
            scheduler = self._get_scheduler()
            job_id = f"pipeline_{schedule_id}"
            if scheduler.get_job(job_id):
                scheduler.remove_job(job_id)

        # Delete from database
        from bson import ObjectId
        result = await db.schedules.delete_one({"_id": ObjectId(schedule_id)})

        deleted = result.deleted_count > 0
        if deleted:
            logger.info("Schedule deleted", schedule_id=schedule_id)

        return deleted

    async def get_schedule(self, schedule_id: str) -> Schedule | None:
        """Get a schedule by ID"""
        db = await self._get_db()
        schedule_doc = await db.get_schedule(schedule_id)
        if schedule_doc:
            return Schedule(**schedule_doc)
        return None

    async def list_schedules(
        self,
        enabled_only: bool = False,
    ) -> list[Schedule]:
        """List all schedules"""
        db = await self._get_db()

        if enabled_only:
            schedules_docs = await db.list_active_schedules()
        else:
            cursor = db.schedules.find().sort("created_at", -1)
            schedules_docs = []
            async for doc in cursor:
                doc["_id"] = str(doc["_id"])
                schedules_docs.append(doc)

        return [Schedule(**doc) for doc in schedules_docs]

    async def run_now(self, schedule_id: str) -> dict[str, Any]:
        """
        Trigger immediate execution of a schedule.

        Args:
            schedule_id: ID of schedule to run

        Returns:
            Pipeline execution result
        """
        logger.info("Manual pipeline trigger", schedule_id=schedule_id)
        return await run_pipeline(schedule_id)

    async def pause_schedule(self, schedule_id: str) -> bool:
        """Pause a schedule"""
        schedule = await self.update_schedule(schedule_id, {"enabled": False})
        return schedule is not None

    async def resume_schedule(self, schedule_id: str) -> bool:
        """Resume a paused schedule"""
        schedule = await self.update_schedule(schedule_id, {"enabled": True})
        return schedule is not None

    async def _add_schedule_job(self, schedule: Schedule) -> None:
        """Add a schedule to APScheduler"""
        scheduler = self._get_scheduler()
        job_id = f"pipeline_{schedule.id}"

        trigger = create_trigger(
            frequency=schedule.frequency,
            cron_expression=schedule.cron_expression,
            run_at=schedule.run_at,
            day_of_week=schedule.day_of_week,
            day_of_month=schedule.day_of_month,
            timezone=schedule.timezone,
        )

        # Wrapper to run async pipeline
        async def execute_pipeline():
            await run_pipeline(schedule.id)

        scheduler.add_job(
            execute_pipeline,
            trigger=trigger,
            id=job_id,
            name=f"Pipeline: {schedule.name}",
            replace_existing=True,
        )

        logger.info(
            "Schedule job added",
            job_id=job_id,
            schedule_name=schedule.name,
            next_run=schedule.next_run_at,
        )

    def get_job_status(self, schedule_id: str) -> dict[str, Any] | None:
        """Get current status of a scheduled job"""
        if not self._started:
            return None

        scheduler = self._get_scheduler()
        job_id = f"pipeline_{schedule_id}"
        job = scheduler.get_job(job_id)

        if not job:
            return None

        return {
            "job_id": job_id,
            "name": job.name,
            "next_run_time": job.next_run_time,
            "pending": job.pending,
        }

    async def get_scheduler_status(self) -> dict[str, Any]:
        """Get overall scheduler status"""
        scheduler = self._get_scheduler()

        jobs = []
        for job in scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            })

        return {
            "running": self._started,
            "job_count": len(jobs),
            "jobs": jobs,
        }
