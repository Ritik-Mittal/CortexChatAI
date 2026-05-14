import os
import uuid
import time
import tempfile
import logging
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Body
)
from typing import List
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

from src.document_processing.doc_processor import DocumentProcessor
from src.embeddings.embedding_generator import EmbeddingGenerator
from src.vector_database.milvus_vector_db import MilvusVectorDB
from src.generation.rag import RAGGenerator

from src.audio_processing.audio_transcriber import AudioTranscriber
from src.audio_processing.youtube_transcriber import YouTubeTranscriber

from src.web_scraping.web_scraper import WebScraper

from src.podcast.script_generator import PodcastScriptGenerator
from src.podcast.text_to_speech import PodcastTTSGenerator

from src.memory.memory_layer import NotebookMemoryLayer

load_dotenv()

# =========================================================
# FORCE FFMPEG GLOBAL PATH
# =========================================================
import os
FFMPEG_BIN = r"FFMPEG_PATH"
if FFMPEG_BIN not in os.environ.get("PATH", ""):
    os.environ["PATH"] += os.pathsep + FFMPEG_BIN

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



# =========================================================
# REQUEST MODELS
# =========================================================

class ChatRequest(BaseModel):
    query: str


class TextUploadRequest(BaseModel):
    text: str


class URLUploadRequest(BaseModel):
    urls: str


class YouTubeUploadRequest(BaseModel):
    url: str


class NoteRequest(BaseModel):
    title: str
    content: str


class PodcastRequest(BaseModel):
    style: str = "conversational"
    length: str = "5 minutes"
    audio: bool = False
    source_ids: List[str] = []


# =========================================================
# GLOBAL STATE
# =========================================================

state = {
    "pipeline": None,
    "sources": [],
    "chat_history": [],
    "notes": [],
    "session_id": str(uuid.uuid4())
}


# =========================================================
# HELPERS
# =========================================================

def pipe():
    if not state["pipeline"]:
        raise HTTPException(
            status_code=500,
            detail="Pipeline not ready"
        )
    return state["pipeline"]


def add_source_record(
    name: str,
    source_type: str,
    chunks: int
):
    state["sources"].append({
        "id": str(uuid.uuid4()),
        "name": name,
        "type": source_type,
        "chunks": chunks,
        "uploaded_at":
            time.strftime(
                "%Y-%m-%d %H:%M"
            )
    })


def add_chunks(
    chunks,
    name,
    source_type
):

    p = pipe()

    embedded = (
        p["embed"]
        .generate_embeddings(
            chunks
        )
    )

    p["db"].insert_embeddings(
        embedded
    )

    add_source_record(
        name,
        source_type,
        len(chunks)
    )


# =========================================================
# LIFESPAN
# =========================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info(
        "Starting backend..."
    )

    embed = EmbeddingGenerator()

    db = MilvusVectorDB(
        collection_name=
            "notebook_lm",
        embedding_dim=
            embed
            .get_embedding_dimension()
    )

    rag = RAGGenerator(
        embedding_generator=
            embed,
        vector_db=db,
        api_key=os.getenv(
            "OPENAI_API_KEY"
        ),
        model_name=
            "gpt-4o-mini"
    )

    memory = NotebookMemoryLayer(
        user_id="default_user",
        session_id=
            state["session_id"]
    )

    podcast = PodcastScriptGenerator(
        api_key=os.getenv(
            "OPENAI_API_KEY"
        )
    )

    tts = PodcastTTSGenerator(
        api_key=os.getenv(
            "OPENAI_API_KEY"
        )
    )

    state["pipeline"] = {
        "doc":
            DocumentProcessor(),

        "embed":
            embed,

        "db":
            db,

        "rag":
            rag,

        "audio":
            AudioTranscriber(
                os.getenv(
                    "ASSEMBLYAI_API_KEY"
                )
            ) if os.getenv(
                "ASSEMBLYAI_API_KEY"
            ) else None,

        "youtube":
            YouTubeTranscriber(
                os.getenv(
                    "ASSEMBLYAI_API_KEY"
                )
            ) if os.getenv(
                "ASSEMBLYAI_API_KEY"
            ) else None,

        "web":
            WebScraper(
                os.getenv(
                    "FIRECRAWL_API_KEY"
                )
            ) if os.getenv(
                "FIRECRAWL_API_KEY"
            ) else None,

        "podcast":
            podcast,

        "tts":
            tts,

        "memory":
            memory
    }

    logger.info(
        "Backend ready"
    )

    yield

    logger.info(
        "Shutdown"
    )


app = FastAPI(
    title="CortexChat AI: Multi-Source Intelligence with Podcast generation",
    lifespan=lifespan
)

app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")



# =========================================================
# ROUTES
# =========================================================

@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------
# FILE UPLOAD
# ---------------------------------------------------------

@app.post("/api/upload/file")
async def upload_file(file: UploadFile = File(...)):
    p = pipe()
    suffix = "." + file.filename.split(".")[-1].lower()

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        path = tmp.name

    try:
        # ── ROUTE BY FILE TYPE ──────────────────────────────
        audio_exts = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".mov"}

        if suffix in audio_exts:
            # audio route
            if not p["audio"]:
                raise HTTPException(400, "ASSEMBLYAI_API_KEY not configured")
            chunks = p["audio"].transcribe_audio(path)
        else:
            # doc route
            chunks = p["doc"].process_document(path)

        # fix source_file to original filename (podcast filter bug fix)
        for chunk in chunks:
            chunk.source_file = file.filename

        add_chunks(chunks, file.filename, "audio" if suffix in audio_exts else "file")
        return {"success": True}

    finally:
        if os.path.exists(path):
            os.unlink(path)

# @app.post("/api/upload/file")
# async def upload_file(file: UploadFile = File(...)):
#     p = pipe()
#     suffix = "." + file.filename.split(".")[-1]
    
#     with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
#         content = await file.read()
#         tmp.write(content)
#         path = tmp.name

#     try:
#         chunks = p["doc"].process_document(path)
        
#         # ── FIX: set source_file to the original filename, not temp path ──
#         for chunk in chunks:
#             chunk.source_file = file.filename   # ← ADD THIS LINE
        
#         add_chunks(chunks, file.filename, "file")
#         return {"success": True}
#     finally:
#         if os.path.exists(path):
#             os.unlink(path)


# ---------------------------------------------------------
# TEXT
# ---------------------------------------------------------

@app.post("/api/upload/text")
def upload_text(
    req: TextUploadRequest
):

    p = pipe()

    chunks = (
        p["doc"]
        .process_text(
            req.text,
            "Pasted Text"
        )
    )

    add_chunks(
        chunks,
        "Pasted Text",
        "text"
    )

    return {
        "success": True
    }


# ---------------------------------------------------------
# URL
# ---------------------------------------------------------

@app.post("/api/upload/url")
def upload_url(
    req: URLUploadRequest
):

    p = pipe()

    if not p["web"]:
        raise HTTPException(
            400,
            "Firecrawl not configured"
        )

    urls = [
        u.strip()
        for u in req.urls.split("\n")
        if u.strip()
    ]

    total = 0

    for url in urls:

        chunks = (
            p["web"]
            .scrape_website(url)
        )

        add_chunks(
            chunks,
            url,
            "web"
        )

        total += len(chunks)

    return {
        "success": True,
        "chunks": total
    }


# ---------------------------------------------------------
# YOUTUBE
# ---------------------------------------------------------

@app.post("/api/upload/youtube")
def upload_youtube(
    req: YouTubeUploadRequest
):

    p = pipe()

    if not p["youtube"]:
        raise HTTPException(
            400,
            "AssemblyAI not configured"
        )

    chunks = (
        p["youtube"]
        .transcribe_youtube_video(
            req.url
        )
    )

    add_chunks(
        chunks,
        req.url,
        "youtube"
    )

    return {
        "success": True
    }


# ---------------------------------------------------------
# CHAT
# ---------------------------------------------------------

# @app.post("/api/chat")
# def chat(
#     req: ChatRequest
# ):

#     if not state["sources"]:
#         raise HTTPException(
#             400,
#             "Upload source first"
#         )

#     p = pipe()

#     result = (
#         p["rag"]
#         .generate_response(
#             req.query
#         )
#     )

#     p["memory"].save_turn(
#         req.query,
#         result.response
#     )

#     msg = {
#         "role":
#             "assistant",

#         "content":
#             result.response,

#         "sources_used":
#             result.sources_used
#     }

#     state[
#         "chat_history"
#     ].append(msg)

#     return {
#         "success": True,
#         "message": msg
#     }
@app.post("/api/chat")
def chat(req: ChatRequest):

    if not state["sources"] and not state["notes"]:
        raise HTTPException(
            status_code=400,
            detail="Upload source or add a note first"
        )

    try:
        p = pipe()

        notes_context = "\n\n".join([
            f"{n['title']}: {n['content']}"
            for n in state["notes"]
        ])

        chat_mem = p["memory"].get_context()

        result = p["rag"].generate_response(
            req.query,
            additional_context=notes_context,
            chat_history=chat_mem
        )

        # -----------------------------------------
        # FIX PROBLEM 1:
        # Ensure response is ALWAYS string
        # -----------------------------------------
        raw_response = result.response

        if raw_response is None:
            response_text = ""

        elif isinstance(raw_response, str):
            response_text = raw_response

        elif isinstance(raw_response, list):
            response_text = "\n".join(
                [str(x) for x in raw_response]
            )

        elif isinstance(raw_response, dict):
            import json
            response_text = json.dumps(
                raw_response,
                indent=2,
                ensure_ascii=False
            )

        else:
            response_text = str(raw_response)

        # Save memory safely
        try:
            p["memory"].save_turn(
                req.query,
                response_text
            )
        except Exception as e:
            logger.warning(
                f"Memory save failed: {e}"
            )

        msg = {
            "role": "assistant",
            "content": response_text,
            "sources_used": getattr(
                result,
                "sources_used",
                []
            )
        }

        state["chat_history"].append({
            "role": "user",
            "content": req.query
        })
        state["chat_history"].append(msg)

        # -----------------------------------------
        # IMPORTANT:
        # Frontend now gets plain string
        # -----------------------------------------
        return {
            "success": True,
            "answer": response_text,
            "message": msg
        }

    except Exception as e:

        # -----------------------------------------
        # FIX PROBLEM 3:
        # Frontend gets proper error bubble
        # -----------------------------------------
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

# ---------------------------------------------------------
# PODCAST
# ---------------------------------------------------------


@app.post("/api/podcast/generate")
def generate_podcast(
    req: PodcastRequest = Body(
        default=PodcastRequest(
            style="conversational",
            length="10 minutes",
            audio=False
        )
    )
):

    try:
        p = pipe()

        # -----------------------------------------
        # SOURCE FILTERING
        # -----------------------------------------
        filter_expr = None
        if req.source_ids:
            # Map IDs to source names
            selected_names = [
                s["name"] for s in state["sources"]
                if s["id"] in req.source_ids
            ]
            
            # Also check notes if they are selected
            # Note: Milvus only has document chunks. Notes are in state["notes"].
            # If notes are selected, we might want to include them manually.
            
            if selected_names:
                import json
                # Milvus filter expression: source_file in ["a.pdf", "b.txt"]
                # JSON dumps uses double quotes which Milvus requires for strings
                filter_expr = f"source_file in {json.dumps(selected_names)}"

        search = p["db"].search(
            query_vector=(
                p["embed"]
                .generate_query_embedding(
                    "main topics summary overview important ideas"
                )
                .tolist()
            ),
            limit=50, # Increased limit for better context
            filter_expr=filter_expr
        )

        # -----------------------------------------
        # BUILD SOURCE TEXT
        # -----------------------------------------
        text_parts = []

        if search:
            for item in search:
                content = item.get("content", "")
                if content:
                    text_parts.append(
                        str(content)[:8000]
                    )

        # -----------------------------------------
        # INCLUDE NOTES
        # -----------------------------------------
        if req.source_ids:
            # Only include selected notes
            for note in state["notes"]:
                if note["id"] in req.source_ids:
                    text_parts.append(f"NOTE ({note['title']}): {note['content']}")
        else:
            # Include all notes if no filtering specified
            for note in state["notes"]:
                text_parts.append(f"NOTE ({note['title']}): {note['content']}")

        text = "\n\n".join(text_parts)

        if not text.strip():
            raise HTTPException(
                status_code=400,
                detail="No content found in the selected sources. Please ensure your sources have been processed correctly."
            )

        # -----------------------------------------
        # GENERATE PODCAST SCRIPT
        # -----------------------------------------
        script = (
            p["podcast"]
            .generate_script_from_text(
                text_content=text,
                source_name="Notebook Sources",
                podcast_style=req.style,
                target_duration=req.length
            )
        )

        # -----------------------------------------
        # OPTIONAL AUDIO
        # -----------------------------------------
        if req.audio:

            files = (
                p["tts"]
                .generate_podcast_audio(
                    script
                )
            )

            return {
                "success": True,
                "script": script.script,
                "audio_files": files
            }

        return {
            "success": True,
            "script": script.script
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Podcast generation failed: {str(e)}"
        )


# ---------------------------------------------------------
# NOTES
# ---------------------------------------------------------

@app.get("/api/notes")
def get_notes():
    return {
        "notes": state["notes"]
    }

@app.post("/api/notes")
def create_note(req: NoteRequest):
    note = {
        "id": str(uuid.uuid4()),
        "title": req.title,
        "content": req.content,
        "created_at": time.strftime("%Y-%m-%d %H:%M")
    }
    state["notes"].append(note)
    return {"success": True, "note": note}

@app.delete("/api/notes/{note_id}")
def delete_note(note_id: str):
    state["notes"] = [n for n in state["notes"] if n.get("id") != note_id]
    return {"success": True}


# ---------------------------------------------------------
# SOURCES
# ---------------------------------------------------------

@app.get("/api/sources")
def get_sources():
    return {
        "sources":
            state["sources"]
    }


# ---------------------------------------------------------
# HISTORY
# ---------------------------------------------------------

@app.get("/api/chat/history")
def history():
    return {
        "history":
            state["chat_history"]
    }


# ---------------------------------------------------------
# RESET
# ---------------------------------------------------------

@app.post("/api/reset")
def reset():

    p = pipe()

    p["db"].drop_and_recreate()

    state["sources"] = []
    state["chat_history"] = []

    p["memory"].clear()

    return {
        "success": True
    }


# =========================================================
# STATIC
# =========================================================

if os.path.exists("static"):
    app.mount(
        "/",
        StaticFiles(
            directory="static",
            html=True
        ),
        name="static"
    )