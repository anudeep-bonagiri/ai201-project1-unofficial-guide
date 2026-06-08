"""Milestone 4 (part 2): retrieval.

Provides a Retriever that supports:
  - semantic search (MiniLM embeddings + ChromaDB cosine distance)
  - keyword search (BM25)                                  [stretch: hybrid]
  - hybrid search via reciprocal rank fusion               [stretch: hybrid]
  - metadata filtering (professor / course / source_type)  [stretch: metadata]

Run directly to print retrieval results for a few sample queries:

    python -m src.retrieve
"""

import json

from rank_bm25 import BM25Okapi

from src.config import CHUNKS_PATH, TOP_K
from src.embed_store import embed_texts, get_collection


def _tokenize(text: str) -> list[str]:
    return [t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t]


class Retriever:
    def __init__(self):
        self.collection = get_collection()
        # Load the same chunks into memory for BM25 (keyword) scoring.
        self.records = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
        self.by_id = {r["id"]: r for r in self.records}
        self.bm25 = BM25Okapi([_tokenize(r["text"]) for r in self.records])
        self.ids = [r["id"] for r in self.records]

    # --- semantic ----------------------------------------------------------
    def semantic(self, query: str, k: int = TOP_K, where: dict | None = None) -> list[dict]:
        embedding = embed_texts([query])[0]
        res = self.collection.query(
            query_embeddings=[embedding],
            n_results=k,
            where=where or None,
        )
        hits = []
        for cid, doc, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            hits.append(
                {
                    "id": cid,
                    "text": doc,
                    "source": meta["source"],
                    "professor": meta.get("professor", "n/a"),
                    "course": meta.get("course", "n/a"),
                    "distance": round(float(dist), 3),
                }
            )
        return hits

    # --- keyword (BM25) ----------------------------------------------------
    def keyword(self, query: str, k: int = TOP_K) -> list[dict]:
        scores = self.bm25.get_scores(_tokenize(query))
        ranked = sorted(zip(self.ids, scores), key=lambda x: x[1], reverse=True)[:k]
        out = []
        for cid, score in ranked:
            r = self.by_id[cid]
            out.append(
                {
                    "id": cid,
                    "text": r["text"],
                    "source": r["source"],
                    "professor": r["professor"],
                    "course": r["course"],
                    "bm25": round(float(score), 3),
                }
            )
        return out

    # --- hybrid (reciprocal rank fusion) -----------------------------------
    def hybrid(self, query: str, k: int = TOP_K, rrf_k: int = 60) -> list[dict]:
        """Combine semantic and BM25 rankings with reciprocal rank fusion.

        RRF score for a chunk = sum over each ranker of 1 / (rrf_k + rank).
        It needs no score normalization across the two very different scales
        (cosine distance vs BM25), which is why it is a robust default.
        """
        pool = max(k * 3, 10)
        sem = self.semantic(query, k=pool)
        kw = self.keyword(query, k=pool)

        scores: dict[str, float] = {}
        meta: dict[str, dict] = {}
        for rank, hit in enumerate(sem):
            scores[hit["id"]] = scores.get(hit["id"], 0) + 1 / (rrf_k + rank)
            meta[hit["id"]] = hit
        for rank, hit in enumerate(kw):
            scores[hit["id"]] = scores.get(hit["id"], 0) + 1 / (rrf_k + rank)
            meta.setdefault(hit["id"], hit)

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:k]
        out = []
        for cid, score in ranked:
            r = self.by_id[cid]
            out.append(
                {
                    "id": cid,
                    "text": r["text"],
                    "source": r["source"],
                    "professor": r["professor"],
                    "course": r["course"],
                    "rrf": round(score, 4),
                }
            )
        return out

    # --- unified entry point ----------------------------------------------
    def retrieve(
        self, query: str, k: int = TOP_K, mode: str = "semantic", where: dict | None = None
    ) -> list[dict]:
        if mode == "semantic":
            return self.semantic(query, k=k, where=where)
        if mode == "keyword":
            return self.keyword(query, k=k)
        if mode == "hybrid":
            return self.hybrid(query, k=k)
        raise ValueError(f"unknown mode: {mode}")


def _demo():
    r = Retriever()
    queries = [
        "What do students say about Dr. Halvorsen's exams in CS 3443?",
        "Which CS professor relies heavily on the CLRS textbook?",
        "What advice do students give for surviving Dr. Reyes's Operating Systems class?",
    ]
    for q in queries:
        print(f"\n=== QUERY: {q}")
        for h in r.semantic(q):
            print(f"  [{h['distance']}] {h['source']}: {h['text'][:110].strip()}...")


if __name__ == "__main__":
    _demo()
