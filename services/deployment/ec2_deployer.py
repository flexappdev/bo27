"""
EC2 Deployment Module
Deploys content to EC2 instances via SSH/SCP
"""
import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any

import httpx

from config.settings import settings
from core.exceptions import DeploymentError
from core.logging import get_logger

logger = get_logger(__name__)


class EC2Deployer:
    """
    Deploys content to EC2 instances.
    Uses SSH/SCP for file transfer and service management.
    """

    def __init__(self) -> None:
        self.instance_id = settings.ec2.instance_id
        self.ssh_key_path = Path(settings.ec2.ssh_key_path).expanduser()
        self.deploy_user = settings.ec2.deploy_user
        self.deploy_path = settings.ec2.deploy_path
        self._instance_ip: str | None = None

    async def _get_instance_ip(self) -> str:
        """Get EC2 instance public IP"""
        if self._instance_ip:
            return self._instance_ip

        if not self.instance_id:
            raise DeploymentError("EC2 instance ID not configured")

        try:
            import boto3

            ec2 = boto3.client("ec2", region_name=settings.s3.region)
            response = ec2.describe_instances(InstanceIds=[self.instance_id])

            reservations = response.get("Reservations", [])
            if not reservations:
                raise DeploymentError(f"Instance not found: {self.instance_id}")

            instance = reservations[0]["Instances"][0]
            self._instance_ip = instance.get("PublicIpAddress")

            if not self._instance_ip:
                raise DeploymentError(f"Instance has no public IP: {self.instance_id}")

            return self._instance_ip

        except ImportError:
            raise DeploymentError("boto3 required for EC2 deployment")

    async def deploy_content(
        self,
        content: dict[str, Any],
        remote_path: str | None = None,
    ) -> dict[str, Any]:
        """
        Deploy a content item to EC2.

        Args:
            content: Content document with asset_url or local_path
            remote_path: Override remote deployment path

        Returns:
            Deployment result
        """
        content_id = content.get("_id") or content.get("id")
        content_type = content.get("content_type", "unknown")

        logger.info(
            "Deploying content to EC2",
            content_id=content_id,
            content_type=content_type,
            instance=self.instance_id,
        )

        try:
            instance_ip = await self._get_instance_ip()
            base_path = remote_path or self.deploy_path

            # Prepare content for deployment
            if content_type == "article":
                # Deploy article as JSON
                result = await self._deploy_article(content, instance_ip, base_path)
            else:
                # Deploy media asset
                result = await self._deploy_asset(content, instance_ip, base_path)

            logger.info(
                "Content deployed to EC2",
                content_id=content_id,
                remote_path=result.get("remote_path"),
            )

            return {
                "success": True,
                "content_id": content_id,
                "instance_id": self.instance_id,
                "remote_path": result.get("remote_path"),
            }

        except Exception as e:
            logger.error(
                "EC2 deployment failed",
                content_id=content_id,
                error=str(e),
            )
            return {
                "success": False,
                "content_id": content_id,
                "error": str(e),
            }

    async def _deploy_article(
        self,
        content: dict[str, Any],
        instance_ip: str,
        base_path: str,
    ) -> dict[str, Any]:
        """Deploy article content as JSON file"""
        content_id = content.get("_id") or content.get("id")

        # Create temporary JSON file
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".json",
            delete=False,
        ) as f:
            json.dump(content, f, default=str, indent=2)
            temp_path = f.name

        try:
            remote_path = f"{base_path}/articles/{content_id}.json"
            await self._scp_file(temp_path, instance_ip, remote_path)
            return {"remote_path": remote_path}
        finally:
            Path(temp_path).unlink(missing_ok=True)

    async def _deploy_asset(
        self,
        content: dict[str, Any],
        instance_ip: str,
        base_path: str,
    ) -> dict[str, Any]:
        """Deploy media asset (image, video, audio)"""
        content_id = content.get("_id") or content.get("id")
        content_type = content.get("content_type", "media")

        # Get asset source
        asset_url = content.get("asset_url")
        local_path = content.get("local_path")

        if local_path and Path(local_path).expanduser().exists():
            # Use local file
            source_path = str(Path(local_path).expanduser())
            extension = Path(local_path).suffix
        elif asset_url:
            # Download to temp file
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.get(asset_url)
                response.raise_for_status()

                # Determine extension from URL or content type
                extension = self._get_extension(asset_url, content)

                with tempfile.NamedTemporaryFile(
                    suffix=extension,
                    delete=False,
                ) as f:
                    f.write(response.content)
                    source_path = f.name
        else:
            raise DeploymentError(f"No asset source for content {content_id}")

        try:
            remote_path = f"{base_path}/{content_type}s/{content_id}{extension}"
            await self._scp_file(source_path, instance_ip, remote_path)
            return {"remote_path": remote_path}
        finally:
            # Clean up temp file if we created one
            if asset_url and not local_path:
                Path(source_path).unlink(missing_ok=True)

    async def _scp_file(
        self,
        local_path: str,
        instance_ip: str,
        remote_path: str,
    ) -> None:
        """Copy file to EC2 via SCP"""
        # Ensure remote directory exists
        remote_dir = str(Path(remote_path).parent)
        await self._ssh_command(
            instance_ip,
            f"mkdir -p {remote_dir}",
        )

        # SCP the file
        scp_cmd = [
            "scp",
            "-i", str(self.ssh_key_path),
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            local_path,
            f"{self.deploy_user}@{instance_ip}:{remote_path}",
        ]

        process = await asyncio.create_subprocess_exec(
            *scp_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise DeploymentError(f"SCP failed: {stderr.decode()}")

    async def _ssh_command(self, instance_ip: str, command: str) -> str:
        """Execute command on EC2 via SSH"""
        ssh_cmd = [
            "ssh",
            "-i", str(self.ssh_key_path),
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            f"{self.deploy_user}@{instance_ip}",
            command,
        ]

        process = await asyncio.create_subprocess_exec(
            *ssh_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise DeploymentError(f"SSH command failed: {stderr.decode()}")

        return stdout.decode()

    async def restart_service(self, service_name: str) -> bool:
        """Restart a service on EC2"""
        try:
            instance_ip = await self._get_instance_ip()
            await self._ssh_command(
                instance_ip,
                f"sudo systemctl restart {service_name}",
            )
            logger.info("Service restarted", service=service_name)
            return True
        except Exception as e:
            logger.error("Failed to restart service", service=service_name, error=str(e))
            return False

    def _get_extension(self, url: str, content: dict[str, Any]) -> str:
        """Get file extension from URL or content type"""
        # Try to get from URL
        path = Path(url.split("?")[0])
        if path.suffix:
            return path.suffix

        # Fall back to content type
        content_type = content.get("content_type", "")
        format_ = content.get("format", "")

        extensions = {
            "image": ".png",
            "video": ".mp4",
            "audio": f".{format_}" if format_ else ".mp3",
        }
        return extensions.get(content_type, "")
