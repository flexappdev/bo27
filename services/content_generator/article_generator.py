"""
Article Generation Module
Generates articles from keywords using LLM and optional Wikipedia research
"""
import re
from datetime import datetime
from typing import Any

import httpx

from core.database import Database
from core.exceptions import ContentGenerationError
from core.logging import get_logger
from models.content import ArticleContent, ContentStatus
from models.requests import KeywordInput

from .clients import OpenRouterClient

logger = get_logger(__name__)


class ArticleGenerator:
    """
    Generates articles from keywords using LLM.
    Supports Wikipedia research for context enrichment.
    """

    def __init__(self, db: Database) -> None:
        self.db = db
        self.llm_client = OpenRouterClient()

    async def generate(
        self,
        keywords: KeywordInput,
        tone: str = "professional",
        section_count: int = 5,
        model: str | None = None,
        include_research: bool = True,
    ) -> ArticleContent:
        """
        Generate an article from keywords.

        Args:
            keywords: Input keywords with primary topic
            tone: Article tone (professional, casual, technical, etc.)
            section_count: Number of article sections
            model: LLM model to use
            include_research: Whether to fetch Wikipedia context

        Returns:
            Generated ArticleContent object
        """
        logger.info(
            "Generating article",
            primary_keyword=keywords.primary,
            tone=tone,
            sections=section_count,
        )

        # Build context from research if enabled
        context = None
        wiki_source = None
        if include_research:
            research = await self._fetch_wikipedia_context(keywords.primary)
            if research:
                context = research.get("content")
                wiki_source = research.get("url")

        # Generate article using LLM
        try:
            generated = await self.llm_client.generate_article_content(
                topic=keywords.primary,
                context=context,
                tone=tone,
                section_count=section_count,
                model=model,
            )
        except Exception as e:
            raise ContentGenerationError(f"Article generation failed: {e}")

        if "error" in generated:
            raise ContentGenerationError(f"LLM returned error: {generated.get('error')}")

        # Normalize and validate generated content
        normalized = self._normalize_content(generated)

        # Calculate metadata
        word_count = self._calculate_word_count(normalized)
        reading_time = max(1, word_count // 200)  # ~200 words per minute

        # Create article content object
        article = ArticleContent(
            content_type="article",
            status=ContentStatus.GENERATED,
            keywords=[keywords.primary] + keywords.secondary,
            title=normalized.get("title", keywords.primary),
            description=normalized.get("description"),
            tags=normalized.get("tags", []) + keywords.tags,
            intro=normalized.get("intro"),
            sections=normalized.get("sections", []),
            cta=normalized.get("cta"),
            word_count=word_count,
            reading_time_minutes=reading_time,
            wiki_source=wiki_source,
            llm_model=model,
            metadata={
                "tone": tone,
                "section_count": section_count,
                "tagline": normalized.get("tagline"),
            },
        )

        # Save to database
        article_dict = article.model_dump(by_alias=True, exclude_none=True)
        article_id = await self.db.save_content(article_dict)
        article.id = article_id

        logger.info(
            "Article generated successfully",
            article_id=article_id,
            title=article.title,
            word_count=word_count,
        )

        return article

    async def _fetch_wikipedia_context(self, topic: str) -> dict[str, Any] | None:
        """Fetch Wikipedia article content for research context"""
        try:
            # Search for Wikipedia article
            search_url = "https://en.wikipedia.org/w/api.php"
            search_params = {
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "format": "json",
                "srlimit": 1,
            }

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(search_url, params=search_params)
                if response.status_code != 200:
                    return None

                data = response.json()
                results = data.get("query", {}).get("search", [])
                if not results:
                    return None

                page_title = results[0]["title"]

                # Fetch article content
                content_params = {
                    "action": "query",
                    "prop": "extracts",
                    "exintro": False,
                    "explaintext": True,
                    "titles": page_title,
                    "format": "json",
                }

                response = await client.get(search_url, params=content_params)
                if response.status_code != 200:
                    return None

                data = response.json()
                pages = data.get("query", {}).get("pages", {})
                page = next(iter(pages.values()), {})
                content = page.get("extract", "")

                return {
                    "title": page_title,
                    "content": content[:6000],  # Limit context size
                    "url": f"https://en.wikipedia.org/wiki/{page_title.replace(' ', '_')}",
                }

        except Exception as e:
            logger.warning("Wikipedia fetch failed", error=str(e), topic=topic)
            return None

    def _normalize_content(self, content: dict[str, Any]) -> dict[str, Any]:
        """Normalize and clean generated content"""
        normalized = {}

        # Clean text fields
        for field in ["title", "tagline", "description", "intro", "cta"]:
            if field in content:
                normalized[field] = self._clean_text(content[field])

        # Clean sections
        if "sections" in content:
            normalized["sections"] = []
            for section in content["sections"]:
                if isinstance(section, dict):
                    normalized["sections"].append({
                        "heading": self._clean_text(section.get("heading", "")),
                        "content": self._clean_text(section.get("content", "")),
                    })

        # Clean tags
        if "tags" in content:
            normalized["tags"] = [
                tag if tag.startswith("#") else f"#{tag}"
                for tag in content["tags"]
                if isinstance(tag, str) and tag.strip()
            ]

        return normalized

    def _clean_text(self, text: str | None) -> str:
        """Clean and normalize text content"""
        if not text:
            return ""
        # Remove excessive whitespace
        text = re.sub(r"\s+", " ", text.strip())
        # Remove markdown artifacts
        text = re.sub(r"[*_]{2,}", "", text)
        return text

    def _calculate_word_count(self, content: dict[str, Any]) -> int:
        """Calculate total word count of article"""
        count = 0
        for field in ["intro", "cta"]:
            if field in content:
                count += len(content[field].split())

        for section in content.get("sections", []):
            count += len(section.get("content", "").split())

        return count
