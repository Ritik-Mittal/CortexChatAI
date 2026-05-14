import os
import hashlib
import logging
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from pathlib import Path

import fitz

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# DATA CLASS
# =========================================================

@dataclass
class DocumentChunk:
    content: str
    source_file: str
    source_type: str

    page_number: Optional[int] = None
    chunk_index: int = 0

    start_char: Optional[int] = None
    end_char: Optional[int] = None

    metadata: Dict[str, Any] = None
    chunk_id: str = ""

    def __post_init__(self):

        if self.metadata is None:
            self.metadata = {}

        if not self.chunk_id:
            self.chunk_id = self.make_id()

    def make_id(self):

        h = hashlib.md5(
            self.content.encode()
        ).hexdigest()[:8]

        return (
            f"{self.source_type}_"
            f"{self.chunk_index}_"
            f"{h}"
        )


# =========================================================
# PROCESSOR
# =========================================================

class DocumentProcessor:

    def __init__(
        self,
        chunk_size: int = 1200,
        overlap: int = 200
    ):

        self.chunk_size = chunk_size
        self.overlap = overlap

        self.supported = {
            ".pdf",
            ".txt",
            ".md"
        }

    # -----------------------------------------------------

    def process_document(
        self,
        file_path: str
    ) -> List[DocumentChunk]:

        path = Path(file_path)

        ext = path.suffix.lower()

        if ext not in self.supported:
            raise ValueError(
                f"Unsupported file: {ext}"
            )

        if ext == ".pdf":
            return self._process_pdf(path)

        return self._process_text(path)

    # -----------------------------------------------------

    def process_text(
        self,
        text: str,
        source_name: str = "Text"
    ) -> List[DocumentChunk]:

        return self.chunk_text(
            text=text,
            source_file=source_name,
            source_type="text"
        )

    # -----------------------------------------------------

    def _process_text(
        self,
        path: Path
    ):

        with open(
            path,
            "r",
            encoding="utf-8"
        ) as f:

            text = f.read()

        return self.chunk_text(
            text=text,
            source_file=path.name,
            source_type="text"
        )

    # -----------------------------------------------------

    def _process_pdf(
        self,
        path: Path
    ):

        doc = fitz.open(path)

        all_chunks = []

        for page_num in range(len(doc)):

            page = doc.load_page(page_num)

            text = page.get_text().strip()

            if not text:
                continue

            page_chunks = self.chunk_text(
                text=text,
                source_file=path.name,
                source_type="pdf",
                page_number=page_num + 1
            )

            all_chunks.extend(page_chunks)

        doc.close()

        logger.info(
            f"PDF processed: {len(all_chunks)} chunks"
        )

        return all_chunks

    # -----------------------------------------------------

    def chunk_text(
        self,
        text: str,
        source_file: str,
        source_type: str,
        page_number: Optional[int] = None
    ) -> List[DocumentChunk]:

        if not text.strip():
            return []

        chunks = []

        start = 0
        idx = 0

        while start < len(text):

            end = min(
                start + self.chunk_size,
                len(text)
            )

            if end < len(text):

                split = max(
                    text.rfind(".", start, end),
                    text.rfind("\n", start, end),
                    text.rfind(" ", start, end)
                )

                if split > start + 400:
                    end = split

            chunk = text[start:end].strip()

            if chunk:

                chunks.append(
                    DocumentChunk(
                        content=chunk,
                        source_file=source_file,
                        source_type=source_type,
                        page_number=page_number,
                        chunk_index=idx,
                        start_char=start,
                        end_char=end,
                        metadata={}
                    )
                )

                idx += 1

            start = end - self.overlap

            if start < 0:
                start = 0

            if end >= len(text):
                break

        logger.info(
            f"Created {len(chunks)} chunks"
        )

        return chunks