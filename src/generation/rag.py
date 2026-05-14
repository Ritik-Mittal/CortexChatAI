import logging
from dataclasses import dataclass
from typing import List, Dict, Any

from openai import OpenAI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# RESULT MODEL
# =========================================================

@dataclass
class RAGResult:
    query: str
    response: str
    sources_used: List[Dict[str, Any]]
    retrieval_count: int


# =========================================================
# RAG GENERATOR
# =========================================================

class RAGGenerator:

    def __init__(
        self,
        embedding_generator,
        vector_db,
        api_key: str,
        model_name: str = "gpt-4o-mini"
    ):

        self.embedding_generator = embedding_generator
        self.vector_db = vector_db

        self.client = OpenAI(
            api_key=api_key
        )

        self.model = model_name

        logger.info(
            f"RAG using {self.model}"
        )

    # -----------------------------------------------------

    def generate_response(
        self,
        query: str,
        top_k: int = 6,
        additional_context: str = "",
        chat_history: str = ""
    ) -> RAGResult:

        if not query.strip():

            return RAGResult(
                query=query,
                response="Please ask a valid question.",
                sources_used=[],
                retrieval_count=0
            )

        try:

            # ---------------------------------------------
            # EMBED QUERY
            # ---------------------------------------------

            query_vector = (
                self.embedding_generator
                .generate_query_embedding(query)
                .tolist()
            )

            # ---------------------------------------------
            # SEARCH
            # ---------------------------------------------

            results = self.vector_db.search(
                query_vector=query_vector,
                limit=top_k
            )

            if not results and not additional_context.strip():

                return RAGResult(
                    query=query,
                    response="No relevant source content found in documents or notes.",
                    sources_used=[],
                    retrieval_count=0
                )

            # ---------------------------------------------
            # CONTEXT BUILD
            # ---------------------------------------------

            context_parts = []
            used_sources = []

            for i, item in enumerate(results):

                ref = f"[{i+1}]"

                content = item["content"]

                context_parts.append(
                    f"{ref} {content}"
                )

                used_sources.append({
                    "reference": ref,
                    "source_file": item["citation"]["source_file"],
                    "source_type": item["citation"]["source_type"],
                    "page_number": item["citation"]["page_number"],
                    "score": item["score"]
                })

            context = "\n\n".join(
                context_parts
            )

            # ---------------------------------------------
            # PROMPT
            # ---------------------------------------------

            notes_injection = ""
            if additional_context.strip():
                notes_injection = f"\nUSER PROVIDED NOTES:\n{additional_context}\n"

            chat_injection = ""
            if chat_history.strip():
                chat_injection = f"\nPREVIOUS CHAT HISTORY:\n{chat_history}\n"

            prompt = f"""
You are a grounded AI assistant. You ONLY answer using the SOURCE CONTEXT below.
If the answer is not found in the sources or notes, respond with:
"I could not find information about this in the uploaded documents."
Do NOT use your training knowledge. Do NOT guess.

Rules:
1. Every factual statement must cite [1], [2] etc.
2. Only use SOURCE CONTEXT and USER PROVIDED NOTES.
3. If context is empty or irrelevant, say so explicitly.
4. Never answer from general knowledge.

SOURCE CONTEXT:
{context if context.strip() else "NO DOCUMENTS UPLOADED. Do not answer from general knowledge."}
{notes_injection}
{chat_injection}

QUESTION: {query}
ANSWER:
"""

            # ---------------------------------------------
            # LLM
            # ---------------------------------------------

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.2,
                max_tokens=1200
            )

            answer = (
                response
                .choices[0]
                .message
                .content
            )

            return RAGResult(
                query=query,
                response=answer,
                sources_used=used_sources,
                retrieval_count=len(results)
            )

        except Exception as e:

            logger.error(str(e))

            return RAGResult(
                query=query,
                response=f"Error: {str(e)}",
                sources_used=[],
                retrieval_count=0
            )

    # -----------------------------------------------------

    def generate_summary(self):

        return self.generate_response(
            query="""
Summarize the uploaded materials.
Main ideas, important points,
key findings, conclusions.
"""
        )