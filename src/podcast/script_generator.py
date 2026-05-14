import json
import logging
from dataclasses import dataclass
from typing import List, Dict, Any

from openai import OpenAI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# DATA MODEL
# =========================================================

@dataclass
class PodcastScript:
    script: List[Dict[str, str]]
    source_document: str
    total_lines: int
    estimated_duration: str

    def to_json(self):

        return json.dumps(
            {
                "script": self.script,
                "source_document":
                    self.source_document,
                "total_lines":
                    self.total_lines,
                "estimated_duration":
                    self.estimated_duration
            },
            indent=2
        )


# =========================================================
# GENERATOR
# =========================================================

class PodcastScriptGenerator:

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-4o-mini"
    ):

        self.client = OpenAI(
            api_key=api_key
        )

        self.model = model_name

        logger.info(
            f"Podcast generator using "
            f"{self.model}"
        )

    # -----------------------------------------------------

    def generate_script_from_text(
        self,
        text_content: str,
        source_name: str = "Source",
        podcast_style: str = "conversational",
        target_duration: str = "5 minutes"
    ) -> PodcastScript:

        clean_text = (
            text_content[:15000]
            if text_content
            else ""
        )

        prompt = self._build_prompt(
            clean_text,
            podcast_style,
            target_duration
        )

        raw = self._call_llm(prompt)

        script_lines = self._parse_json(
            raw
        )

        return PodcastScript(
            script=script_lines,
            source_document=
                source_name,
            total_lines=
                len(script_lines),
            estimated_duration=
                target_duration
        )

    # -----------------------------------------------------

    def _build_prompt(
        self,
        text: str,
        style: str,
        duration: str
    ) -> str:

        # style_map = {
        #     "conversational":
        #         "friendly natural discussion",

        #     "professional":
        #         "sharp polished expert tone",

        #     "educational":
        #         "teacher explains concepts clearly",

        #     "debate":
        #         "hosts challenge ideas respectfully",

        #     "news":
        #         "journalistic summary style"
        # }
        style_map = {
            "conversational": "Create a natural, friendly conversation between two hosts discussing the document. They should build on each other's points and occasionally ask clarifying questions.",
            "educational": "Create an educational discussion where one speaker explains concepts and the other asks thoughtful questions to help clarify complex topics for listeners.",
            "interview": "Create an interview format where Speaker 1 acts as the interviewer asking questions and Speaker 2 provides detailed explanations from the document.",
            "debate": "Create a thoughtful discussion where speakers present different perspectives on the topics, maintaining respect while exploring various viewpoints.",
            "news": "Create a concise news summary discussion covering the main points of the document in a journalistic style.",
            "professional": "Create a sharp, polished discussion between two experts presenting information from the document in a formal, professional tone."
        }

        chosen = style_map.get(
            style,
            style_map[
                "conversational"
            ]
        )

        return f"""
Create a two-host podcast conversation.

Hosts:
Speaker 1
Speaker 2

Style:
{chosen}

Duration:
{duration}

Rules:
1. Natural engaging speech
2. Alternate speakers
3. Short paragraphs
4. Explain ideas clearly
5. Use only source material
6. Add intro + outro
7. Output valid JSON only

Required JSON format:

{{
  "script": [
    {{"Speaker 1": "Welcome..."}},
    {{"Speaker 2": "Glad to be here..."}}
  ]
}}

SOURCE MATERIAL:
{text}

Generate now.
"""

    # -----------------------------------------------------

    def _call_llm(
        self,
        prompt: str
    ) -> str:

        response = (
            self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role":
                            "user",
                        "content":
                            prompt
                    }
                ],
                temperature=0.8,
                max_tokens=2200
            )
        )

        return (
            response
            .choices[0]
            .message
            .content
        )

    # -----------------------------------------------------

    def _parse_json(
        self,
        raw: str
    ) -> List[Dict[str, str]]:

        txt = raw.strip()

        if txt.startswith(
            "```json"
        ):
            txt = txt[
                7:-3
            ].strip()

        elif txt.startswith(
            "```"
        ):
            txt = txt[
                3:-3
            ].strip()

        try:

            data = json.loads(
                txt
            )

            lines = (
                data.get(
                    "script",
                    []
                )
            )

            clean = []

            expected = (
                "Speaker 1"
            )

            for row in lines:

                if (
                    not isinstance(
                        row,
                        dict
                    )
                    or len(row) != 1
                ):
                    continue

                speaker = list(
                    row.keys()
                )[0]

                text = list(
                    row.values()
                )[0].strip()

                if not text:
                    continue

                if speaker not in [
                    "Speaker 1",
                    "Speaker 2"
                ]:
                    speaker = expected

                clean.append(
                    {
                        speaker:
                            text
                    }
                )

                expected = (
                    "Speaker 2"
                    if expected ==
                    "Speaker 1"
                    else
                    "Speaker 1"
                )

            if len(clean) < 2:
                raise ValueError(
                    "Invalid script"
                )

            return clean

        except Exception as e:

            logger.error(
                f"JSON parse fail: {e}"
            )

            return [
                {
                    "Speaker 1":
                    "Welcome to today's episode."
                },
                {
                    "Speaker 2":
                    "We'll discuss the uploaded material shortly."
                }
            ]