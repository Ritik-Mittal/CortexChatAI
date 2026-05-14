import os
import uuid
import asyncio
import logging
from pathlib import Path
from typing import List

from pydub import AudioSegment

# =========================================================
# FORCE FFMPEG PATH (WINDOWS)
# =========================================================
FFMPEG_BIN = r"FFMPEG_PATH"
os.environ["PATH"] += os.pathsep + FFMPEG_BIN

AudioSegment.converter = os.path.join(FFMPEG_BIN, "ffmpeg.exe")
AudioSegment.ffmpeg = os.path.join(FFMPEG_BIN, "ffmpeg.exe")
AudioSegment.ffprobe = os.path.join(FFMPEG_BIN, "ffprobe.exe")

# =========================================================
# OPTIONAL IMPORTS
# =========================================================
try:
    import edge_tts
except Exception:
    edge_tts = None

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# PODCAST TTS GENERATOR
# Hybrid:
#   1) Edge-TTS (FREE)
#   2) OpenAI fallback
# =========================================================

class PodcastTTSGenerator:

    def __init__(
        self,
        api_key: str = None,
        openai_model: str = "gpt-4o-mini-tts"
    ):

        self.model = openai_model

        self.client = None
        if api_key and OpenAI:
            self.client = OpenAI(api_key=api_key)

        # -------------------------------------------------
        # Voices
        # -------------------------------------------------
        self.edge_voice_map = {
            "Speaker 1": "en-US-GuyNeural",
            "Speaker 2": "en-US-JennyNeural"
        }

        self.openai_voice_map = {
            "Speaker 1": "alloy",
            "Speaker 2": "nova"
        }

        logger.info("Podcast Hybrid TTS Ready")

    # =====================================================
    # PUBLIC
    # =====================================================

    def generate_podcast_audio(
        self,
        podcast_script,
        output_dir: str = "outputs/podcast"
    ) -> List[str]:

        Path(output_dir).mkdir(
            parents=True,
            exist_ok=True
        )

        temp_files = []

        for i, row in enumerate(podcast_script.script):

            speaker = list(row.keys())[0]
            text = list(row.values())[0].strip()

            if not text:
                continue

            file_path = os.path.join(
                output_dir,
                f"part_{i+1:03d}.mp3"
            )

            success = self._generate_with_edge(
                text=text,
                speaker=speaker,
                output=file_path
            )

            if not success:
                logger.warning(
                    f"Edge failed -> OpenAI fallback ({speaker})"
                )

                self._generate_with_openai(
                    text=text,
                    speaker=speaker,
                    output=file_path
                )

            temp_files.append(file_path)

        final_file = self._merge_audio(
            temp_files=temp_files,
            output_dir=output_dir
        )

        logger.info(f"Podcast ready: {final_file}")

        return [final_file]

    # =====================================================
    # EDGE TTS
    # =====================================================

    def _generate_with_edge(
        self,
        text: str,
        speaker: str,
        output: str
    ) -> bool:

        if edge_tts is None:
            return False

        voice = self.edge_voice_map.get(
            speaker,
            "en-US-GuyNeural"
        )

        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            loop.run_until_complete(
                self._edge_async(
                    text=text[:4500],
                    voice=voice,
                    output=output
                )
            )

            loop.close()

            return os.path.exists(output)

        except Exception as e:
            logger.warning(f"Edge-TTS failed: {e}")
            return False

    async def _edge_async(
        self,
        text: str,
        voice: str,
        output: str
    ):

        communicate = edge_tts.Communicate(
            text=text,
            voice=voice
        )

        await communicate.save(output)

    # =====================================================
    # OPENAI FALLBACK
    # =====================================================

    def _generate_with_openai(
        self,
        text: str,
        speaker: str,
        output: str
    ):

        if self.client is None:
            raise Exception(
                "OpenAI client unavailable"
            )

        voice = self.openai_voice_map.get(
            speaker,
            "alloy"
        )

        with self.client.audio.speech.with_streaming_response.create(
            model=self.model,
            voice=voice,
            input=text[:4000]
        ) as response:

            response.stream_to_file(output)

    # =====================================================
    # MERGE AUDIO
    # =====================================================

    def _merge_audio(
        self,
        temp_files: List[str],
        output_dir: str
    ) -> str:

        final_audio = AudioSegment.empty()

        for f in temp_files:

            if not os.path.exists(f):
                continue

            try:
                seg = AudioSegment.from_mp3(f)
                final_audio += seg
                final_audio += AudioSegment.silent(
                    duration=350
                )

            except Exception as e:
                logger.warning(
                    f"Skip file {f}: {e}"
                )

        final_name = (
            f"podcast_{uuid.uuid4().hex[:8]}.mp3"
        )

        final_path = os.path.join(
            output_dir,
            final_name
        )

        final_audio.export(
            final_path,
            format="mp3"
        )

        return "/" + final_path.replace("\\", "/")