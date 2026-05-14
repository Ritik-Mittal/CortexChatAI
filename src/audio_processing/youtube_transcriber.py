import os
import re
import shutil
import logging
import tempfile
from pathlib import Path
from typing import List, Optional

import yt_dlp
import assemblyai as aai

from src.document_processing.doc_processor import DocumentChunk

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# YOUTUBE TRANSCRIBER
# =========================================================

class YouTubeTranscriber:

    def __init__(
        self,
        assemblyai_api_key: str
    ):

        self.api_key = assemblyai_api_key

        aai.settings.api_key = self.api_key

        self.temp_dir = (
            Path(tempfile.gettempdir())
            / "cortexchat_youtube"
        )

        self.temp_dir.mkdir(
            exist_ok=True
        )

        self.ffmpeg_dir = self._find_ffmpeg()

        logger.info(
            "YouTubeTranscriber ready"
        )

    # -----------------------------------------------------

    def _find_ffmpeg(self):

        ffmpeg = shutil.which(
            "ffmpeg"
        )

        if ffmpeg:
            return str(
                Path(ffmpeg).parent
            )

        return None

    # -----------------------------------------------------

    def extract_video_id(
        self,
        url: str
    ) -> Optional[str]:

        patterns = [
            r"v=([a-zA-Z0-9_-]{11})",
            r"youtu\.be/([a-zA-Z0-9_-]{11})"
        ]

        for pattern in patterns:

            match = re.search(
                pattern,
                url
            )

            if match:
                return match.group(1)

        return None

    # -----------------------------------------------------

    def download_audio(
        self,
        url: str
    ) -> str:

        video_id = self.extract_video_id(
            url
        )

        if not video_id:
            raise ValueError(
                "Invalid YouTube URL"
            )

        output = (
            self.temp_dir /
            f"{video_id}.%(ext)s"
        )

        opts = {
            "format":
                "m4a/bestaudio/best",

            "outtmpl":
                str(output),

            "quiet": True,
            "no_warnings": True,
            "noplaylist": True
        }

        if self.ffmpeg_dir:
            opts["ffmpeg_location"] = (
                self.ffmpeg_dir
            )

        with yt_dlp.YoutubeDL(
            opts
        ) as ydl:

            ydl.download([url])

        for ext in [
            ".m4a",
            ".webm",
            ".mp3"
        ]:

            file_path = (
                self.temp_dir /
                f"{video_id}{ext}"
            )

            if file_path.exists():
                return str(file_path)

        raise FileNotFoundError(
            "Downloaded audio not found"
        )

    # -----------------------------------------------------

    def transcribe_audio(
        self,
        audio_path: str
    ):

        config = aai.TranscriptionConfig(

            # REQUIRED IN LATEST SDK
            speech_models=[
                "universal-3-pro", "universal-2"
            ],

            speaker_labels=True,
            punctuate=True,
            format_text=True
        )

        transcriber = aai.Transcriber()

        transcript = transcriber.transcribe(
            audio_path,
            config=config
        )

        if transcript.status == "error":
            raise Exception(transcript.error)

        return transcript

    # -----------------------------------------------------

    def transcript_to_chunks(
        self,
        transcript,
        source_name: str,
        url: str
    ) -> List[DocumentChunk]:

        chunks = []

        # CASE 1: Speaker utterances exist
        if transcript.utterances:

            big_text = ""

            for utt in transcript.utterances:
                line = f"Speaker {utt.speaker}: {utt.text}\n"
                big_text += line

            # Split into safe chunks
            chunk_size = 5000

            parts = [
                big_text[i:i+chunk_size]
                for i in range(0, len(big_text), chunk_size)
            ]

            for i, part in enumerate(parts):
                chunks.append(
                    DocumentChunk(
                        content=part,
                        source_file=source_name,
                        source_type="youtube",
                        chunk_index=i,
                        metadata={"url": url}
                    )
                )

        # CASE 2: No utterances
        else:

            text = transcript.text

            chunk_size = 5000

            parts = [
                text[i:i+chunk_size]
                for i in range(0, len(text), chunk_size)
            ]

            for i, part in enumerate(parts):
                chunks.append(
                    DocumentChunk(
                        content=part,
                        source_file=source_name,
                        source_type="youtube",
                        chunk_index=i,
                        metadata={"url": url}
                    )
                )

        return chunks

    # -----------------------------------------------------

    def transcribe_youtube_video(
        self,
        url: str,
        cleanup: bool = True
    ) -> List[DocumentChunk]:

        audio_path = None

        try:

            logger.info(
                f"Downloading {url}"
            )

            audio_path = self.download_audio(
                url
            )

            logger.info(
                "Transcribing..."
            )

            transcript = (
                self.transcribe_audio(
                    audio_path
                )
            )

            video_id = (
                self.extract_video_id(
                    url
                ) or "youtube"
            )

            chunks = (
                self.transcript_to_chunks(
                    transcript,
                    source_name=(
                        f"YouTube_{video_id}"
                    ),
                    url=url
                )
            )

            logger.info(
                f"Created {len(chunks)} chunks"
            )

            return chunks

        finally:

            if (
                cleanup
                and audio_path
                and os.path.exists(
                    audio_path
                )
            ):
                os.unlink(audio_path)