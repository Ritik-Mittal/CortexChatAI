import os
import logging
from pathlib import Path
from typing import List

import assemblyai as aai

from src.document_processing.doc_processor import DocumentChunk

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# AUDIO TRANSCRIBER
# Modern AssemblyAI version
# =========================================================

class AudioTranscriber:

    def __init__(
        self,
        api_key: str
    ):

        if not api_key:
            raise ValueError(
                "ASSEMBLYAI_API_KEY missing"
            )

        aai.settings.api_key = api_key

        self.supported = {
            ".mp3",
            ".wav",
            ".m4a",
            ".aac",
            ".ogg",
            ".flac",
            ".mp4",
            ".mov"
        }

        logger.info(
            "AudioTranscriber ready"
        )

    # -----------------------------------------------------

    def transcribe_audio(
        self,
        audio_path: str
    ) -> List[DocumentChunk]:

        path = Path(audio_path)

        if not path.exists():
            raise FileNotFoundError(
                audio_path
            )

        if path.suffix.lower() not in self.supported:
            raise ValueError(
                "Unsupported audio type"
            )

        # config = aai.TranscriptionConfig(
        #     speaker_labels=True
        # )
        config = aai.TranscriptionConfig(
            speech_models=["universal-3-pro", "universal-2"],  # ADD THIS
            speaker_labels=True,
            punctuate=True,
            format_text=True
        )

        transcriber = aai.Transcriber()

        transcript = (
            transcriber.transcribe(
                str(path),
                config=config
            )
        )

        if transcript.status == "error":
            raise Exception(
                transcript.error
            )

        return self._to_chunks(
            transcript,
            path.name
        )

    # -----------------------------------------------------

    def _to_chunks(
        self,
        transcript,
        source_name: str
    ) -> List[DocumentChunk]:

        chunks = []

        if transcript.utterances:

            for i, utt in enumerate(
                transcript.utterances
            ):

                chunks.append(
                    DocumentChunk(
                        content=(
                            f"Speaker "
                            f"{utt.speaker}: "
                            f"{utt.text}"
                        ),
                        source_file=
                            source_name,
                        source_type=
                            "audio",
                        chunk_index=i,
                        start_char=
                            utt.start,
                        end_char=
                            utt.end,
                        metadata={}
                    )
                )

        else:

            text = transcript.text

            parts = [
                text[i:i+1200]
                for i in range(
                    0,
                    len(text),
                    1200
                )
            ]

            for i, part in enumerate(
                parts
            ):

                chunks.append(
                    DocumentChunk(
                        content=part,
                        source_file=
                            source_name,
                        source_type=
                            "audio",
                        chunk_index=i,
                        metadata={}
                    )
                )

        logger.info(
            f"Created "
            f"{len(chunks)} chunks"
        )

        return chunks