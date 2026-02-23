"""
External API clients for content generation
"""
import uuid
from typing import Any

import httpx

from config.settings import settings
from core.exceptions import ExternalAPIError
from core.logging import get_logger

logger = get_logger(__name__)


class RunwareClient:
    """
    Client for Runware API - handles image, video, and audio generation.
    Implements async HTTP calls with retry logic.
    """

    def __init__(self) -> None:
        self.api_base = settings.runware.api_base
        self.api_key = settings.runware.api_key.get_secret_value()
        self.timeout = httpx.Timeout(30.0, connect=10.0)

    def _get_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def create_image(
        self,
        prompt: str,
        model: str | None = None,
        width: int = 1024,
        height: int = 1024,
        negative_prompt: str | None = None,
        seed: int | None = None,
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        """Submit image generation request to Runware"""
        task_uuid = str(uuid.uuid4())
        model = model or settings.runware.default_image_model

        payload = {
            "taskType": "imageInference",
            "taskUUID": task_uuid,
            "model": model,
            "positivePrompt": prompt,
            "width": width,
            "height": height,
            "numberResults": 1,
        }
        if negative_prompt:
            payload["negativePrompt"] = negative_prompt
        if seed:
            payload["seed"] = seed
        if webhook_url:
            payload["webhookUrl"] = webhook_url

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.api_base}/tasks",
                headers=self._get_headers(),
                json=[payload],
            )

            if response.status_code != 200:
                raise ExternalAPIError(
                    f"Runware image generation failed: {response.text}",
                    api_name="runware",
                    status_code=response.status_code,
                    response_body=response.text,
                )

            result = response.json()
            logger.info("Runware image task submitted", task_uuid=task_uuid, model=model)
            return {"task_uuid": task_uuid, "response": result}

    async def create_video(
        self,
        prompt: str,
        model: str | None = None,
        width: int = 864,
        height: int = 480,
        duration: int = 5,
        frame_image_url: str | None = None,
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        """Submit video generation request to Runware"""
        task_uuid = str(uuid.uuid4())
        model = model or settings.runware.default_video_model

        payload = {
            "taskType": "videoInference",
            "taskUUID": task_uuid,
            "model": model,
            "positivePrompt": prompt,
            "width": width,
            "height": height,
            "duration": duration,
        }
        if frame_image_url:
            payload["inputImage"] = frame_image_url
        if webhook_url:
            payload["webhookUrl"] = webhook_url

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.api_base}/tasks",
                headers=self._get_headers(),
                json=[payload],
            )

            if response.status_code != 200:
                raise ExternalAPIError(
                    f"Runware video generation failed: {response.text}",
                    api_name="runware",
                    status_code=response.status_code,
                    response_body=response.text,
                )

            result = response.json()
            logger.info("Runware video task submitted", task_uuid=task_uuid, model=model)
            return {"task_uuid": task_uuid, "response": result}

    async def create_audio(
        self,
        prompt: str | None = None,
        text_to_speech: str | None = None,
        model: str | None = None,
        duration: int = 30,
        voice_id: str | None = None,
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        """Submit audio generation request to Runware"""
        task_uuid = str(uuid.uuid4())
        model = model or settings.runware.default_audio_model

        payload = {
            "taskType": "audioInference",
            "taskUUID": task_uuid,
            "model": model,
            "duration": duration,
        }
        if prompt:
            payload["prompt"] = prompt
        if text_to_speech:
            payload["text"] = text_to_speech
        if voice_id:
            payload["voiceId"] = voice_id
        if webhook_url:
            payload["webhookUrl"] = webhook_url

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.api_base}/tasks",
                headers=self._get_headers(),
                json=[payload],
            )

            if response.status_code != 200:
                raise ExternalAPIError(
                    f"Runware audio generation failed: {response.text}",
                    api_name="runware",
                    status_code=response.status_code,
                    response_body=response.text,
                )

            result = response.json()
            logger.info("Runware audio task submitted", task_uuid=task_uuid, model=model)
            return {"task_uuid": task_uuid, "response": result}

    async def get_balance(self) -> dict[str, Any]:
        """Get current Runware credits balance"""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{self.api_base}/balance",
                headers=self._get_headers(),
            )
            if response.status_code != 200:
                raise ExternalAPIError(
                    "Failed to get Runware balance",
                    api_name="runware",
                    status_code=response.status_code,
                )
            return response.json()


class OpenRouterClient:
    """
    Client for OpenRouter API - handles LLM text generation.
    """

    def __init__(self) -> None:
        self.api_base = settings.openrouter.api_base
        self.api_key = settings.openrouter.api_key.get_secret_value()
        self.timeout = httpx.Timeout(120.0, connect=10.0)

    def _get_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://bo27.local",
        }

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Submit chat completion request to OpenRouter"""
        model = model or settings.openrouter.default_model

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = response_format

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.api_base}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            )

            if response.status_code != 200:
                raise ExternalAPIError(
                    f"OpenRouter completion failed: {response.text}",
                    api_name="openrouter",
                    status_code=response.status_code,
                    response_body=response.text,
                )

            result = response.json()
            logger.info("OpenRouter completion received", model=model)
            return result

    async def generate_article_content(
        self,
        topic: str,
        context: str | None = None,
        tone: str = "professional",
        section_count: int = 5,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Generate structured article content using LLM"""
        system_prompt = f"""You are an expert article writer. Generate a well-structured article
in JSON format. The tone should be {tone}. Include exactly {section_count} main sections.

Return a JSON object with this exact schema:
{{
    "title": "Article title",
    "tagline": "Short catchy tagline",
    "description": "SEO meta description (150-160 chars)",
    "intro": "Introduction paragraph",
    "tags": ["#Tag1", "#Tag2"],
    "sections": [
        {{"heading": "Section heading", "content": "Section content..."}}
    ],
    "cta": "Call to action text"
}}"""

        user_prompt = f"Topic: {topic}"
        if context:
            user_prompt += f"\n\nContext/Research:\n{context[:6000]}"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = await self.chat_completion(
            messages=messages,
            model=model,
            response_format={"type": "json_object"},
        )

        # Extract content from response
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "{}")

        import json

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.error("Failed to parse LLM response as JSON", response=content)
            return {"error": "Failed to parse response", "raw": content}
