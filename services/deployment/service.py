"""
Deployment Service
Main orchestrator for content deployment to various targets
"""
from datetime import datetime
from typing import Any

from core.database import Database, get_database
from core.exceptions import DeploymentError
from core.logging import get_logger
from models.content import ContentStatus
from models.requests import DeploymentRequest
from models.responses import DeploymentResponse

from .s3_deployer import S3Deployer
from .ec2_deployer import EC2Deployer

logger = get_logger(__name__)


class DeploymentService:
    """
    Main service for content deployment.
    Orchestrates deployment to S3, EC2, and other targets.
    """

    def __init__(self, db: Database | None = None) -> None:
        self._db = db
        self._s3_deployer: S3Deployer | None = None
        self._ec2_deployer: EC2Deployer | None = None

    async def _get_db(self) -> Database:
        if self._db is None:
            self._db = await get_database()
        return self._db

    def _get_s3_deployer(self) -> S3Deployer:
        if self._s3_deployer is None:
            self._s3_deployer = S3Deployer()
        return self._s3_deployer

    def _get_ec2_deployer(self) -> EC2Deployer:
        if self._ec2_deployer is None:
            self._ec2_deployer = EC2Deployer()
        return self._ec2_deployer

    async def deploy(
        self,
        request: DeploymentRequest | None = None,
        content_ids: list[str] | None = None,
        target: str | None = None,
        **kwargs: Any,
    ) -> DeploymentResponse:
        """
        Deploy content to specified targets.

        Args:
            request: Full deployment request
            content_ids: List of content IDs to deploy
            target: Single target override
            **kwargs: Additional deployment options

        Returns:
            DeploymentResponse with results
        """
        # Handle both request object and individual params
        if request:
            content_ids = request.content_ids
            targets = request.targets
            dry_run = request.dry_run
            s3_prefix = request.s3_prefix
            s3_acl = request.s3_acl
            ec2_path = request.ec2_path
            restart_service = request.restart_service
            service_name = request.service_name
        else:
            content_ids = content_ids or []
            targets = [target] if target else kwargs.get("targets", ["s3"])
            dry_run = kwargs.get("dry_run", False)
            s3_prefix = kwargs.get("s3_prefix", "content/")
            s3_acl = kwargs.get("s3_acl", "public-read")
            ec2_path = kwargs.get("ec2_path")
            restart_service = kwargs.get("restart_service", False)
            service_name = kwargs.get("service_name")

        logger.info(
            "Starting deployment",
            content_count=len(content_ids),
            targets=targets,
            dry_run=dry_run,
        )

        response = DeploymentResponse(
            success=True,
            deployed_count=0,
            failed_count=0,
            targets_completed=[],
            targets_failed=[],
            deployed_urls=[],
            errors=[],
        )

        if dry_run:
            response.message = f"Dry run: would deploy {len(content_ids)} items to {targets}"
            return response

        # Fetch content documents
        db = await self._get_db()
        contents = []
        for content_id in content_ids:
            content = await db.get_content(content_id)
            if content:
                contents.append(content)
            else:
                response.errors.append(f"Content not found: {content_id}")

        if not contents:
            response.success = False
            response.message = "No valid content to deploy"
            return response

        # Deploy to each target
        for target in targets:
            try:
                if target == "s3":
                    results = await self._deploy_to_s3(
                        contents,
                        prefix=s3_prefix,
                        acl=s3_acl,
                    )
                elif target == "ec2":
                    results = await self._deploy_to_ec2(
                        contents,
                        remote_path=ec2_path,
                    )
                    if restart_service and service_name:
                        ec2 = self._get_ec2_deployer()
                        await ec2.restart_service(service_name)
                else:
                    response.errors.append(f"Unknown target: {target}")
                    response.targets_failed.append(target)
                    continue

                # Process results
                for result in results:
                    if result["success"]:
                        response.deployed_count += 1
                        if result.get("s3_url"):
                            response.deployed_urls.append(result["s3_url"])
                        elif result.get("remote_path"):
                            response.deployed_urls.append(result["remote_path"])

                        # Update content status
                        await self._update_content_deployed(
                            result["content_id"],
                            target,
                            result,
                        )
                    else:
                        response.failed_count += 1
                        response.errors.append(result.get("error", "Unknown error"))

                response.targets_completed.append(target)

            except Exception as e:
                error_msg = f"Deployment to {target} failed: {e}"
                logger.error(error_msg)
                response.errors.append(error_msg)
                response.targets_failed.append(target)

        # Set overall success
        response.success = response.failed_count == 0 and len(response.targets_failed) == 0
        response.message = (
            f"Deployed {response.deployed_count} items to {len(response.targets_completed)} targets"
            if response.success
            else f"Deployment completed with {response.failed_count} failures"
        )

        logger.info(
            "Deployment completed",
            success=response.success,
            deployed=response.deployed_count,
            failed=response.failed_count,
        )

        return response

    async def _deploy_to_s3(
        self,
        contents: list[dict[str, Any]],
        prefix: str,
        acl: str,
    ) -> list[dict[str, Any]]:
        """Deploy content items to S3"""
        s3 = self._get_s3_deployer()
        results = []

        for content in contents:
            result = await s3.deploy_content(content, prefix=prefix, acl=acl)
            results.append(result)

        return results

    async def _deploy_to_ec2(
        self,
        contents: list[dict[str, Any]],
        remote_path: str | None,
    ) -> list[dict[str, Any]]:
        """Deploy content items to EC2"""
        ec2 = self._get_ec2_deployer()
        results = []

        for content in contents:
            result = await ec2.deploy_content(content, remote_path=remote_path)
            results.append(result)

        return results

    async def _update_content_deployed(
        self,
        content_id: str,
        target: str,
        result: dict[str, Any],
    ) -> None:
        """Update content document after successful deployment"""
        db = await self._get_db()

        update = {
            "_id": content_id,
            "status": ContentStatus.PUBLISHED.value,
            "published_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

        # Store deployment info
        if target == "s3":
            update["s3_url"] = result.get("s3_url")
            update["s3_key"] = result.get("s3_key")
        elif target == "ec2":
            update["ec2_path"] = result.get("remote_path")

        await db.save_content(update)

    async def get_deployment_status(
        self,
        content_id: str,
    ) -> dict[str, Any]:
        """Get deployment status for a content item"""
        db = await self._get_db()
        content = await db.get_content(content_id)

        if not content:
            return {"error": "Content not found"}

        return {
            "content_id": content_id,
            "status": content.get("status"),
            "published_at": content.get("published_at"),
            "s3_url": content.get("s3_url"),
            "ec2_path": content.get("ec2_path"),
        }

    async def rollback(
        self,
        content_id: str,
        target: str,
    ) -> bool:
        """
        Rollback a deployment (delete from target).

        Args:
            content_id: Content ID to rollback
            target: Deployment target

        Returns:
            True if rollback successful
        """
        db = await self._get_db()
        content = await db.get_content(content_id)

        if not content:
            raise DeploymentError(f"Content not found: {content_id}")

        try:
            if target == "s3":
                s3_key = content.get("s3_key")
                if s3_key:
                    s3 = self._get_s3_deployer()
                    await s3.delete_deployed(s3_key)

                    # Update content status
                    await db.save_content({
                        "_id": content_id,
                        "status": ContentStatus.APPROVED.value,
                        "s3_url": None,
                        "s3_key": None,
                        "updated_at": datetime.utcnow(),
                    })

            logger.info("Deployment rolled back", content_id=content_id, target=target)
            return True

        except Exception as e:
            logger.error("Rollback failed", content_id=content_id, error=str(e))
            return False
