"""
S3 Deployment Module
Deploys content assets to AWS S3
"""
import asyncio
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from config.settings import settings
from core.exceptions import DeploymentError
from core.logging import get_logger

logger = get_logger(__name__)


class S3Deployer:
    """
    Deploys content to AWS S3.
    Handles file uploads, URL fetching, and ACL management.
    """

    def __init__(self) -> None:
        self.bucket = settings.s3.bucket_name
        self.region = settings.s3.region
        self._client = None

    def _get_client(self):
        """Get or create boto3 S3 client"""
        if self._client is None:
            import boto3

            self._client = boto3.client(
                "s3",
                region_name=self.region,
                aws_access_key_id=settings.s3.access_key.get_secret_value(),
                aws_secret_access_key=settings.s3.secret_key.get_secret_value(),
                endpoint_url=settings.s3.endpoint_url,
            )
        return self._client

    async def deploy_content(
        self,
        content: dict[str, Any],
        prefix: str = "content/",
        acl: str = "public-read",
    ) -> dict[str, Any]:
        """
        Deploy a content item to S3.

        Args:
            content: Content document with asset_url or local_path
            prefix: S3 key prefix
            acl: S3 ACL (public-read, private, etc.)

        Returns:
            Deployment result with S3 URL
        """
        content_id = content.get("_id") or content.get("id")
        content_type = content.get("content_type", "unknown")

        logger.info(
            "Deploying content to S3",
            content_id=content_id,
            content_type=content_type,
            bucket=self.bucket,
        )

        try:
            # Determine source
            asset_url = content.get("asset_url")
            local_path = content.get("local_path")

            if not asset_url and not local_path:
                raise DeploymentError(f"Content {content_id} has no asset to deploy")

            # Generate S3 key
            extension = self._get_extension(content)
            s3_key = f"{prefix}{content_type}/{content_id}{extension}"

            # Upload to S3
            if local_path:
                s3_url = await self._upload_file(local_path, s3_key, acl)
            else:
                s3_url = await self._upload_from_url(asset_url, s3_key, acl)

            logger.info(
                "Content deployed to S3",
                content_id=content_id,
                s3_url=s3_url,
            )

            return {
                "success": True,
                "content_id": content_id,
                "s3_key": s3_key,
                "s3_url": s3_url,
                "bucket": self.bucket,
            }

        except Exception as e:
            logger.error(
                "S3 deployment failed",
                content_id=content_id,
                error=str(e),
            )
            return {
                "success": False,
                "content_id": content_id,
                "error": str(e),
            }

    async def _upload_file(
        self,
        local_path: str,
        s3_key: str,
        acl: str,
    ) -> str:
        """Upload local file to S3"""
        path = Path(local_path).expanduser()
        if not path.exists():
            raise DeploymentError(f"Local file not found: {local_path}")

        content_type, _ = mimetypes.guess_type(str(path))
        content_type = content_type or "application/octet-stream"

        client = self._get_client()

        # Run sync boto3 call in thread pool
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: client.upload_file(
                str(path),
                self.bucket,
                s3_key,
                ExtraArgs={"ACL": acl, "ContentType": content_type},
            ),
        )

        return self._get_s3_url(s3_key)

    async def _upload_from_url(
        self,
        url: str,
        s3_key: str,
        acl: str,
    ) -> str:
        """Fetch URL content and upload to S3"""
        async with httpx.AsyncClient(timeout=60.0) as http_client:
            response = await http_client.get(url)
            response.raise_for_status()
            data = response.content
            content_type = response.headers.get("content-type", "application/octet-stream")

        client = self._get_client()

        # Run sync boto3 call in thread pool
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: client.put_object(
                Bucket=self.bucket,
                Key=s3_key,
                Body=data,
                ACL=acl,
                ContentType=content_type,
            ),
        )

        return self._get_s3_url(s3_key)

    def _get_s3_url(self, key: str) -> str:
        """Get public S3 URL for a key"""
        if settings.s3.endpoint_url:
            # Custom endpoint (e.g., MinIO, LocalStack)
            return f"{settings.s3.endpoint_url}/{self.bucket}/{key}"
        return f"https://{self.bucket}.s3.{self.region}.amazonaws.com/{key}"

    def _get_extension(self, content: dict[str, Any]) -> str:
        """Get file extension for content type"""
        content_type = content.get("content_type", "")
        format_ = content.get("format", "")

        extensions = {
            "article": ".json",
            "image": ".png",
            "video": ".mp4",
            "audio": f".{format_}" if format_ else ".mp3",
        }
        return extensions.get(content_type, "")

    async def list_deployed(self, prefix: str = "content/") -> list[dict[str, Any]]:
        """List deployed content in S3"""
        client = self._get_client()

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.list_objects_v2(Bucket=self.bucket, Prefix=prefix),
        )

        items = []
        for obj in response.get("Contents", []):
            items.append({
                "key": obj["Key"],
                "size": obj["Size"],
                "last_modified": obj["LastModified"].isoformat(),
                "url": self._get_s3_url(obj["Key"]),
            })

        return items

    async def delete_deployed(self, s3_key: str) -> bool:
        """Delete a deployed object from S3"""
        client = self._get_client()

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: client.delete_object(Bucket=self.bucket, Key=s3_key),
        )

        logger.info("Deleted from S3", key=s3_key)
        return True
