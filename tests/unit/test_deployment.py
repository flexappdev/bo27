"""
Unit tests for Deployment Service
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime


class TestS3Deployer:
    """Tests for S3Deployer"""

    @pytest.mark.asyncio
    async def test_deploy_content_from_url(self, mock_database):
        """Test deploying content from a URL to S3"""
        from services.deployment.s3_deployer import S3Deployer

        deployer = S3Deployer()

        content = {
            "_id": "content_id",
            "content_type": "image",
            "asset_url": "https://example.com/image.png",
        }

        # Mock boto3 client
        mock_s3_client = MagicMock()

        with patch.object(deployer, "_get_client", return_value=mock_s3_client):
            with patch("httpx.AsyncClient") as mock_http:
                mock_response = AsyncMock()
                mock_response.status_code = 200
                mock_response.content = b"image data"
                mock_response.headers = {"content-type": "image/png"}
                mock_response.raise_for_status = MagicMock()

                mock_client_instance = AsyncMock()
                mock_client_instance.get.return_value = mock_response
                mock_client_instance.__aenter__.return_value = mock_client_instance
                mock_client_instance.__aexit__.return_value = None
                mock_http.return_value = mock_client_instance

                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_in_executor = AsyncMock(return_value=None)

                    result = await deployer.deploy_content(content)

        assert result["success"] is True
        assert result["content_id"] == "content_id"
        assert "s3_key" in result

    def test_get_extension(self):
        """Test file extension determination"""
        from services.deployment.s3_deployer import S3Deployer

        deployer = S3Deployer()

        assert deployer._get_extension({"content_type": "article"}) == ".json"
        assert deployer._get_extension({"content_type": "image"}) == ".png"
        assert deployer._get_extension({"content_type": "video"}) == ".mp4"
        assert deployer._get_extension({"content_type": "audio", "format": "wav"}) == ".wav"


class TestEC2Deployer:
    """Tests for EC2Deployer"""

    @pytest.mark.asyncio
    async def test_ssh_command(self):
        """Test SSH command execution"""
        from services.deployment.ec2_deployer import EC2Deployer

        deployer = EC2Deployer()
        deployer._instance_ip = "1.2.3.4"

        with patch("asyncio.create_subprocess_exec") as mock_subprocess:
            mock_process = AsyncMock()
            mock_process.returncode = 0
            mock_process.communicate.return_value = (b"output", b"")
            mock_subprocess.return_value = mock_process

            result = await deployer._ssh_command("1.2.3.4", "echo test")

            assert result == "output"


class TestDeploymentService:
    """Tests for DeploymentService"""

    @pytest.mark.asyncio
    async def test_deploy_to_s3(self, mock_database, sample_deployment_request):
        """Test deployment to S3"""
        from services.deployment.service import DeploymentService

        mock_database.get_content.return_value = {
            "_id": "content_id",
            "content_type": "article",
            "status": "generated",
            "asset_url": "https://example.com/content",
        }

        service = DeploymentService(mock_database)

        mock_s3 = AsyncMock()
        mock_s3.deploy_content.return_value = {
            "success": True,
            "content_id": "content_id",
            "s3_key": "content/article/content_id.json",
            "s3_url": "https://bucket.s3.amazonaws.com/content/article/content_id.json",
        }

        with patch.object(service, "_get_s3_deployer", return_value=mock_s3):
            response = await service.deploy(sample_deployment_request)

        assert response.success is True
        assert response.deployed_count == 1
        assert "s3" in response.targets_completed

    @pytest.mark.asyncio
    async def test_deploy_dry_run(self, mock_database, sample_deployment_request):
        """Test deployment dry run"""
        from services.deployment.service import DeploymentService

        sample_deployment_request.dry_run = True

        service = DeploymentService(mock_database)
        response = await service.deploy(sample_deployment_request)

        assert response.success is True
        assert "Dry run" in response.message

    @pytest.mark.asyncio
    async def test_rollback_deployment(self, mock_database):
        """Test deployment rollback"""
        from services.deployment.service import DeploymentService

        mock_database.get_content.return_value = {
            "_id": "content_id",
            "s3_key": "content/article/content_id.json",
            "s3_url": "https://bucket.s3.amazonaws.com/content/article/content_id.json",
        }

        service = DeploymentService(mock_database)

        mock_s3 = AsyncMock()
        mock_s3.delete_deployed.return_value = True

        with patch.object(service, "_get_s3_deployer", return_value=mock_s3):
            result = await service.rollback("content_id", "s3")

        assert result is True
        mock_s3.delete_deployed.assert_called_once()
