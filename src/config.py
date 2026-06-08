"""Shared configuration for the Unofficial Guide RAG pipeline.

Centralizing these constants keeps the chunking strategy, embedding model, and
retrieval settings from drifting between scripts. The numbers here match the
choices documented in planning.md.
"""

from pathlib import Path

# --- Paths -------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = ROOT / "documents"
CHUNKS_PATH = ROOT / "data" / "chunks.json"
CHROMA_DIR = ROOT / "chroma_db"
COLLECTION_NAME = "unofficial_guide"

# --- Chunking ----------------------------------------------------------------
# These documents are collections of short, self-contained student reviews and
# forum comments. The natural unit of meaning is a single review/comment, so the
# default strategy is structure-aware: split on review/comment boundaries, then
# merge fragments that are too small and split blocks that run too long.
CHUNK_SIZE = 500        # target max characters per chunk
CHUNK_OVERLAP = 80      # characters of overlap when a long block must be split
MIN_CHUNK_CHARS = 120   # merge anything shorter than this into its neighbor

# --- Embeddings --------------------------------------------------------------
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- Retrieval ---------------------------------------------------------------
TOP_K = 4               # chunks returned per query by default

# --- Generation (LLM) --------------------------------------------------------
# The project's recommended free stack is Groq's llama-3.3-70b-versatile.
# These can be overridden with environment variables so the same code can run
# against any OpenAI-compatible endpoint without editing the committed defaults.
LLM_MODEL = "llama-3.3-70b-versatile"
LLM_BASE_URL = "https://api.groq.com/openai/v1"
