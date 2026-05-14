import logging
from typing import List
from urllib.parse import urlparse

from firecrawl import FirecrawlApp

from src.document_processing.doc_processor import DocumentChunk

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# WEB SCRAPER (FIXED FOR LATEST FIRECRAWL SDK)
# =========================================================

class WebScraper:

    def __init__(self, api_key: str):

        if not api_key:
            raise ValueError("FIRECRAWL_API_KEY missing")

        self.client = FirecrawlApp(api_key=api_key)

        logger.info("WebScraper ready")

    # =====================================================
    # MAIN SCRAPE
    # =====================================================

    def scrape_website(self, url: str) -> List[DocumentChunk]:

        logger.info(f"Scraping {url}")

        try:
            # latest sdk supports scrape()
            result = self.client.scrape(
                url,
                formats=["markdown"]
            )

        except Exception:
            try:
                # fallback older sdk
                result = self.client.scrape_url(
                    url=url,
                    formats=["markdown"]
                )
            except Exception as e:
                raise RuntimeError(
                    f"Firecrawl scrape failed: {str(e)}"
                )

        markdown = self._extract_markdown(result)

        if not markdown.strip():
            raise ValueError("No content extracted from website")

        title = url # Use full URL as source name for consistency with filter logic

        return self._chunk_text(
            text=markdown,
            source_name=title,
            source_url=url
        )

    # =====================================================
    # RESULT PARSER
    # =====================================================

    def _extract_markdown(self, result) -> str:

        if result is None:
            return ""

        # dict response
        if isinstance(result, dict):

            if "markdown" in result:
                return result["markdown"] or ""

            if "data" in result and isinstance(result["data"], dict):
                return result["data"].get("markdown", "")

            if "content" in result:
                return result["content"] or ""

        # object response
        if hasattr(result, "markdown"):
            return result.markdown or ""

        if hasattr(result, "data"):
            data = result.data
            if isinstance(data, dict):
                return data.get("markdown", "")

        return str(result)

    # =====================================================
    # DOMAIN
    # =====================================================

    def _domain_name(self, url: str) -> str:
        try:
            return urlparse(url).netloc
        except:
            return url

    # =====================================================
    # CHUNKER
    # =====================================================

    def _chunk_text(
        self,
        text: str,
        source_name: str,
        source_url: str,
        chunk_size: int = 1200,
        overlap: int = 200
    ) -> List[DocumentChunk]:

        chunks = []

        start = 0
        idx = 0
        total = len(text)

        while start < total:

            end = min(start + chunk_size, total)

            if end < total:

                split = max(
                    text.rfind("\n", start, end),
                    text.rfind(".", start, end),
                    text.rfind(" ", start, end)
                )

                if split > start + 400:
                    end = split

            content = text[start:end].strip()

            if content:
                chunks.append(
                    DocumentChunk(
                        content=content[:8000],   # safe cap
                        source_file=source_name,
                        source_type="web",
                        page_number=None,
                        chunk_index=idx,
                        start_char=start,
                        end_char=end,
                        metadata={
                            "url": source_url
                        }
                    )
                )
                idx += 1

            if end >= total:
                break

            start = max(end - overlap, start + 1)

        logger.info(f"Created {len(chunks)} web chunks")

        return chunks