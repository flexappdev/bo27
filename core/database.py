"""
BO27 Database Module
Async MongoDB client with connection pooling and repository pattern
"""
import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure

from config.settings import settings
from .logging import get_logger
from .exceptions import DatabaseError

logger = get_logger(__name__)


class Database:
    """
    Async MongoDB database wrapper with connection management.
    Implements repository pattern for content, jobs, and schedules.
    """

    def __init__(self) -> None:
        self._client: AsyncIOMotorClient | None = None
        self._db: AsyncIOMotorDatabase | None = None
        self._connected: bool = False

    @property
    def client(self) -> AsyncIOMotorClient:
        if not self._client:
            raise DatabaseError("Database not connected. Call connect() first.")
        return self._client

    @property
    def db(self) -> AsyncIOMotorDatabase:
        if not self._db:
            raise DatabaseError("Database not connected. Call connect() first.")
        return self._db

    async def connect(self) -> None:
        """Establish connection to MongoDB"""
        if self._connected:
            return

        try:
            self._client = AsyncIOMotorClient(
                settings.database.uri,
                serverSelectionTimeoutMS=5000,
                maxPoolSize=50,
                minPoolSize=10,
            )
            # Verify connection
            await self._client.admin.command("ping")
            self._db = self._client[settings.database.db_name]
            self._connected = True
            logger.info(
                "Connected to MongoDB",
                uri=settings.database.uri,
                database=settings.database.db_name,
            )
        except ConnectionFailure as e:
            logger.error("Failed to connect to MongoDB", error=str(e))
            raise DatabaseError(f"Failed to connect to MongoDB: {e}")

    async def disconnect(self) -> None:
        """Close database connection"""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
            self._connected = False
            logger.info("Disconnected from MongoDB")

    @property
    def is_connected(self) -> bool:
        return self._connected

    # Collection accessors
    @property
    def content(self):
        """Content collection"""
        return self.db[settings.database.content_collection]

    @property
    def jobs(self):
        """Jobs collection"""
        return self.db[settings.database.jobs_collection]

    @property
    def schedules(self):
        """Schedules collection"""
        return self.db[settings.database.schedules_collection]

    # Content repository methods
    async def save_content(self, content: dict[str, Any]) -> str:
        """Save content item, returns document ID"""
        from datetime import datetime

        content["updated_at"] = datetime.utcnow()
        if "_id" in content and content["_id"]:
            await self.content.update_one(
                {"_id": content["_id"]},
                {"$set": content},
                upsert=True,
            )
            return str(content["_id"])
        else:
            content["created_at"] = datetime.utcnow()
            result = await self.content.insert_one(content)
            return str(result.inserted_id)

    async def get_content(self, content_id: str) -> dict[str, Any] | None:
        """Get content by ID"""
        from bson import ObjectId

        try:
            doc = await self.content.find_one({"_id": ObjectId(content_id)})
            if doc:
                doc["_id"] = str(doc["_id"])
            return doc
        except Exception:
            return None

    async def list_content(
        self,
        content_type: str | None = None,
        status: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """List content with optional filters"""
        query: dict[str, Any] = {}
        if content_type:
            query["content_type"] = content_type
        if status:
            query["status"] = status

        cursor = self.content.find(query).sort("created_at", -1).skip(skip).limit(limit)
        results = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results

    # Job repository methods
    async def save_job(self, job: dict[str, Any]) -> str:
        """Save job, returns document ID"""
        from datetime import datetime

        job["updated_at"] = datetime.utcnow()
        if "_id" in job and job["_id"]:
            await self.jobs.update_one(
                {"_id": job["_id"]},
                {"$set": job},
                upsert=True,
            )
            return str(job["_id"])
        else:
            job["created_at"] = datetime.utcnow()
            result = await self.jobs.insert_one(job)
            return str(result.inserted_id)

    async def get_job(self, job_id: str) -> dict[str, Any] | None:
        """Get job by ID"""
        from bson import ObjectId

        try:
            doc = await self.jobs.find_one({"_id": ObjectId(job_id)})
            if doc:
                doc["_id"] = str(doc["_id"])
            return doc
        except Exception:
            return None

    async def get_job_by_task_uuid(self, task_uuid: str) -> dict[str, Any] | None:
        """Get job by external task UUID"""
        doc = await self.jobs.find_one({"task_uuid": task_uuid})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def update_job_status(
        self,
        task_uuid: str,
        status: str,
        result: dict[str, Any] | None = None,
    ) -> bool:
        """Update job status by task UUID"""
        from datetime import datetime

        update: dict[str, Any] = {
            "$set": {
                "status": status,
                "updated_at": datetime.utcnow(),
            }
        }
        if result:
            update["$set"]["result"] = result
        if status in ("success", "failed"):
            update["$set"]["completed_at"] = datetime.utcnow()

        result_op = await self.jobs.update_one({"task_uuid": task_uuid}, update)
        return result_op.modified_count > 0

    # Schedule repository methods
    async def save_schedule(self, schedule: dict[str, Any]) -> str:
        """Save schedule, returns document ID"""
        from datetime import datetime

        schedule["updated_at"] = datetime.utcnow()
        if "_id" in schedule and schedule["_id"]:
            await self.schedules.update_one(
                {"_id": schedule["_id"]},
                {"$set": schedule},
                upsert=True,
            )
            return str(schedule["_id"])
        else:
            schedule["created_at"] = datetime.utcnow()
            result = await self.schedules.insert_one(schedule)
            return str(result.inserted_id)

    async def get_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        """Get schedule by ID"""
        from bson import ObjectId

        try:
            doc = await self.schedules.find_one({"_id": ObjectId(schedule_id)})
            if doc:
                doc["_id"] = str(doc["_id"])
            return doc
        except Exception:
            return None

    async def list_active_schedules(self) -> list[dict[str, Any]]:
        """List all enabled schedules"""
        cursor = self.schedules.find({"enabled": True}).sort("next_run_at", 1)
        results = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results

    async def update_schedule_run(
        self,
        schedule_id: str,
        success: bool,
        next_run_at: Any,
    ) -> bool:
        """Update schedule after a run"""
        from datetime import datetime
        from bson import ObjectId

        update: dict[str, Any] = {
            "$set": {
                "last_run_at": datetime.utcnow(),
                "next_run_at": next_run_at,
                "updated_at": datetime.utcnow(),
            },
            "$inc": {
                "run_count": 1,
                "success_count" if success else "failure_count": 1,
            },
        }
        result = await self.schedules.update_one(
            {"_id": ObjectId(schedule_id)},
            update,
        )
        return result.modified_count > 0


# Global database instance
_database: Database | None = None


async def get_database() -> Database:
    """Get the database instance, connecting if necessary"""
    global _database
    if _database is None:
        _database = Database()
    if not _database.is_connected:
        await _database.connect()
    return _database


@asynccontextmanager
async def database_session() -> AsyncGenerator[Database, None]:
    """Context manager for database sessions"""
    db = await get_database()
    try:
        yield db
    finally:
        pass  # Connection pooling handles cleanup
