# CortexChat AI: Multi-Source Intelligence with Podcast generation
In this project we build an open-source implementation of CortexChat AI that grounds AI responses in your documents with accurate citations. Built with modern AI technologies including RAG (Retrieval-Augmented Generation), vector databases, and conversational memory.

## Overview
CortexChat AI is a document-grounded AI assistant that allows you to:
- Upload and process multiple document types (PDF, text, audio, YouTube videos, web pages)
- Ask questions and receive cited, verifiable answers
- Maintain conversational context intelligently across sessions
- Generate AI podcasts from your documents
- Clean and intuitive web interface

### Tech Stack
- **Backend:** FastAPI for robust and asynchronous API endpoints.
- **Frontend:** Vanilla HTML, CSS, and JS served statically by FastAPI.
- **Processing:** PyMuPDF (documents), AssemblyAI (audio/video), Firecrawl (web scraping).
- **AI/RAG:** GPT-4o-mini (or Gemini) for LLM generation, Milvus for vector embeddings and search.
- **Memory:** Zep's temporal knowledge graphs as the memory layer.
- **Podcast/TTS:** Edge-TTS (with OpenAI fallback) and OpenAI script generation.

## Architecture
The application follows a decoupled architecture served through a unified FastAPI application:
- `static/`: Contains the vanilla web frontend (HTML, CSS, JS).
- `app.py`: The FastAPI backend which handles all API routes, orchestrates the AI pipeline, and mounts the `static/` directory.

## Data Flow
1. Document Ingestion: User uploads PDF, audio, video, text, or web URL via the frontend.
2. Processing: Content extracted with metadata (page numbers, timestamps, and other metadata).
3. Chunking: Text split into overlapping segments preserving context.
4. Embedding: Chunks converted to vector representations.
5. Storage: Vectors stored in Milvus with citation metadata.
6. Query: User asks question → Query embedded → Semantic search.
7. Retrieval: Top-k relevant chunks retrieved with metadata.
8. Generation: Agent generates cited response using memory.
9. Memory: Conversation saved to Zep for future context.

## Installation & Setup

**Prerequisites**: Python 3.11+, FFmpeg (for audio/podcast processing)

1. **Install dependencies:**
    First, install `uv` (recommended) and set up the environment:
    ```bash
    # MacOS/Linux
    curl -LsSf https://astral.sh/uv/install.sh | sh

    # Windows
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    ```

    Install dependencies:
    ```bash
    # Create virtual environment and activate it
    uv venv
    source .venv/bin/activate  # MacOS/Linux
    .venv\Scripts\activate     # Windows

    # Install dependencies
    uv sync
    ```

2. **Set up environment variables:**
   Create a `.env` file with your API keys as specified in `.env.example` file:
   ```env
   OPENAI_API_KEY=<YOUR_OPENAI_API_KEY>
   ASSEMBLYAI_API_KEY=<YOUR_ASSEMBLYAI_API_KEY>
   FIRECRAWL_API_KEY=<YOUR_FIRECRAWL_API_KEY>
   ZEP_API_KEY=<YOUR_ZEP_API_KEY>
   ```

## Usage
Start the FastAPI server:
```bash
uvicorn app:app --reload
```
The app will automatically mount the frontend. Open your browser and navigate to http://localhost:8000 to use CortexChat AI.

## Project Structure
```text
├── 📂 src/                            # Backend source code and logic
│   ├── 📂 audio_processing/           # Audio & YouTube transcription
│   ├── 📂 document_processing/        # Document parsing and chunking
│   ├── 📂 embeddings/                 # Vector embeddings generation
│   ├── 📂 generation/                 # RAG pipeline and response generation
│   ├── 📂 memory/                     # Conversation memory management
│   ├── 📂 podcast/                    # Podcast generation system
│   ├── 📂 vector_database/            # Vector storage and search
│   └── 📂 web_scraping/               # Web content extraction
│
├── 📂 static/                         # Frontend web assets
│   ├── index.html                     # Main UI
│   ├── style.css                      # UI styling
│   └── script.js                      # Client-side logic
│
├── 📱 app.py                          # FastAPI application and routes
├── 📋 pyproject.toml                  # Project configuration and dependencies
├── 📋 uv.lock                         # UV lock file
├── 🐍 .python-version                 # Python version specification
├── 📝 .env.example                    # Example configuration file
└── 📝 README.md                       # Project documentation
```

## Key Features
- **Citation-First Approach**: Every claim is backed by specific sources with page numbers and references.
- **Memory-Powered**: Uses temporal knowledge graphs to remember context and preferences during conversations.
- **Multi-Format Support**: Process PDFs, text files, audio recordings, YouTube videos and web content seamlessly.
- **Efficient Retrieval**: All relevant chunks retrieved intelligently along with citation metadata.
- **AI Podcast Generation**: Transform documents into engaging multi-speaker podcast conversations.