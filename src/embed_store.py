"""Milestone 4 (part 1): embed chunks and load them into ChromaDB.

Embeds every chunk from data/chunks.json with all-MiniLM-L6-v2 and stores them in
a persistent ChromaDB collection together with source metadata (source file,
source type, professor, course, chunk index) for attribution and filtering.

Run directly to (re)build the vector store:

    python -m src.embed_store
"""

import json
import shutil

import chromadb
from sentence_transformers import SentenceTransformer

from src.config import (
    CHROMA_DIR,
    CHUNKS_PATH,
    COLLECTION_NAME,
    EMBEDDING_MODEL,
)

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Load the embedding model once and reuse it (it is slow to construct)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_model().encode(texts, normalize_embeddings=True).tolist()


def get_collection(reset: bool = False):
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    # Cosine space matches the normalized MiniLM embeddings.
    return client.get_or_create_collection(
        name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )


def build_store() -> int:
    if not CHUNKS_PATH.exists():
        raise SystemExit("data/chunks.json not found. Run `python -m src.ingest` first.")
    records = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))

    # Start from a clean collection so re-runs do not duplicate or stale entries.
    if CHROMA_DIR.exists():
        shutil.rmtree(CHROMA_DIR)
    collection = get_collection(reset=True)

    print(f"Embedding {len(records)} chunks with {EMBEDDING_MODEL} ...")
    embeddings = embed_texts([r["text"] for r in records])

    collection.add(
        ids=[r["id"] for r in records],
        documents=[r["text"] for r in records],
        embeddings=embeddings,
        metadatas=[
            {
                "source": r["source"],
                "source_type": r["source_type"],
                "professor": r["professor"],
                "course": r["course"],
                "chunk_index": r["chunk_index"],
            }
            for r in records
        ],
    )
    print(f"Stored {collection.count()} chunks in ChromaDB at {CHROMA_DIR}")
    return collection.count()


if __name__ == "__main__":
    build_store()
