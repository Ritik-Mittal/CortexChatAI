import os
import logging
import numpy as np
from dataclasses import dataclass
from typing import List, Dict, Any

from openai import OpenAI
from src.document_processing.doc_processor import DocumentChunk

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# DATA CLASS
# =========================================================

@dataclass
class EmbeddedChunk:
    chunk: DocumentChunk
    embedding: np.ndarray
    embedding_model: str

    def to_vector_db_format(self) -> Dict[str, Any]:
        return {
            "id": self.chunk.chunk_id[:100],
            "vector": self.embedding.tolist(),

            "content": self.chunk.content[:8000],

            "source_file": self.chunk.source_file[:500],
            "source_type": self.chunk.source_type[:30],

            "page_number": self.chunk.page_number or -1,
            "chunk_index": self.chunk.chunk_index,

            "start_char": self.chunk.start_char or -1,
            "end_char": self.chunk.end_char or -1,

            "embedding_model": self.embedding_model[:100]
        }


# =========================================================
# EMBEDDING GENERATOR
# =========================================================

class EmbeddingGenerator:

    def __init__(self):

        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            raise ValueError("OPENAI_API_KEY missing")

        self.client = OpenAI(api_key=api_key)

        self.model_name = "text-embedding-3-small"
        self.embedding_dim = 1536

        # safe chunk size for embedding model
        self.max_chars = 4000

        logger.info(
            f"Embedding model loaded: {self.model_name}"
        )

    # -----------------------------------------------------

    def get_embedding_dimension(self) -> int:
        return self.embedding_dim

    # -----------------------------------------------------

    def split_text(
        self,
        text: str
    ) -> List[str]:

        if len(text) <= self.max_chars:
            return [text]

        parts = []
        start = 0

        while start < len(text):

            end = start + self.max_chars

            if end >= len(text):
                parts.append(text[start:].strip())
                break

            split_at = text.rfind(
                " ",
                start,
                end
            )

            if split_at == -1:
                split_at = end

            chunk = text[start:split_at].strip()

            if chunk:
                parts.append(chunk)

            start = split_at

        return parts

    # -----------------------------------------------------

    def embed_text(
        self,
        text: str
    ) -> np.ndarray:

        response = self.client.embeddings.create(
            model=self.model_name,
            input=text
        )

        vector = response.data[0].embedding

        return np.array(
            vector,
            dtype=np.float32
        )

    # -----------------------------------------------------

    def generate_embeddings(
        self,
        chunks: List[DocumentChunk]
    ) -> List[EmbeddedChunk]:

        if not chunks:
            return []

        embedded_chunks = []

        for chunk in chunks:

            text_parts = self.split_text(
                chunk.content
            )

            for i, text_part in enumerate(text_parts):

                vector = self.embed_text(
                    text_part
                )

                new_chunk = DocumentChunk(
                    content=text_part,
                    source_file=chunk.source_file,
                    source_type=chunk.source_type,
                    page_number=chunk.page_number,

                    chunk_index=(
                        chunk.chunk_index * 100
                    ) + i,

                    start_char=chunk.start_char,
                    end_char=chunk.end_char,
                    metadata=chunk.metadata
                )

                new_chunk.chunk_id = (
                    f"{chunk.chunk_id}_{i}"
                )

                embedded_chunks.append(
                    EmbeddedChunk(
                        chunk=new_chunk,
                        embedding=vector,
                        embedding_model=self.model_name
                    )
                )

        logger.info(
            f"Generated {len(embedded_chunks)} embeddings"
        )

        return embedded_chunks

    # -----------------------------------------------------

    def generate_query_embedding(
        self,
        query: str
    ) -> np.ndarray:

        return self.embed_text(query)