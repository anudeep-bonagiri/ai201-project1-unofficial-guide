"""Milestone 5: grounded generation with source attribution.

Wires retrieval to an LLM. The system prompt forces the model to answer ONLY
from the retrieved chunks and to refuse with a fixed phrase when the context is
insufficient. Source attribution is appended programmatically from the retrieved
chunks' metadata, so citations do not depend on the model remembering to add them.

The default stack is Groq's llama-3.3-70b-versatile (the project's recommended
free tier). The client reads GROQ_API_KEY from .env. To run against any other
OpenAI-compatible endpoint, set LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL instead.
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

from src.config import LLM_BASE_URL, LLM_MODEL, TOP_K
from src.retrieve import Retriever

load_dotenv()

REFUSAL = "I don't have enough information on that in the documents I was given."

SYSTEM_PROMPT = (
    "You are The Unofficial Guide, a question-answering assistant for University "
    "of Texas at San Antonio (UTSA) Computer Science students. You answer using "
    "ONLY the student reviews and forum posts provided in the CONTEXT block.\n\n"
    "Rules:\n"
    "1. Use only facts stated in the CONTEXT. Do not use any outside or prior "
    "knowledge about these professors, courses, or UTSA.\n"
    "2. If the CONTEXT does not contain enough information to answer, reply with "
    f"exactly: \"{REFUSAL}\" and nothing else.\n"
    "3. Do not guess, infer numbers that are not stated, or fill gaps with what is "
    "typical. If a specific detail is not in the CONTEXT, say it is not mentioned.\n"
    "4. Cite the source file(s) you used inline, like (source: rmp_halvorsen_cs3443.txt).\n"
    "5. Keep answers concise and specific to what students actually said."
)

_retriever: Retriever | None = None
_client: OpenAI | None = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever


def get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "No API key found. Add GROQ_API_KEY or LLM_API_KEY to .env "
                "(Groq: https://console.groq.com, xAI: https://console.x.ai)."
            )
        base_url = os.getenv("LLM_BASE_URL", LLM_BASE_URL)
        _client = OpenAI(api_key=api_key, base_url=base_url)
    return _client


def _format_context(chunks: list[dict]) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        blocks.append(f"[Source {i}: {c['source']}]\n{c['text']}")
    return "\n\n".join(blocks)


def _condense_followup(question: str, history: list[dict]) -> str:
    """Conversational memory (stretch): rewrite a follow-up that depends on prior
    turns into a standalone query so retrieval has the missing context."""
    if not history:
        return question
    convo = "\n".join(f"User: {h['question']}\nAssistant: {h['answer']}" for h in history[-3:])
    prompt = (
        "Given the conversation so far and a follow-up question, rewrite the "
        "follow-up as a standalone question that includes any professor or course "
        "names implied by the conversation. Return only the rewritten question.\n\n"
        f"Conversation:\n{convo}\n\nFollow-up: {question}\n\nStandalone question:"
    )
    model = os.getenv("LLM_MODEL", LLM_MODEL)
    resp = get_client().chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=80,
    )
    return resp.choices[0].message.content.strip()


def ask(
    question: str,
    mode: str = "semantic",
    k: int = TOP_K,
    where: dict | None = None,
    history: list[dict] | None = None,
) -> dict:
    """Retrieve, generate a grounded answer, and attach source attribution.

    Returns {answer, sources, chunks, retrieval_query}.
    """
    retriever = get_retriever()
    retrieval_query = _condense_followup(question, history) if history else question
    chunks = retriever.retrieve(retrieval_query, k=k, mode=mode, where=where)

    if not chunks:
        return {"answer": REFUSAL, "sources": [], "chunks": [], "retrieval_query": retrieval_query}

    context = _format_context(chunks)
    user_msg = (
        f"CONTEXT:\n{context}\n\n"
        f"QUESTION: {question}\n\n"
        "Answer using only the CONTEXT above. Cite the source file(s) you used."
    )
    model = os.getenv("LLM_MODEL", LLM_MODEL)
    resp = get_client().chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0,
        max_tokens=400,
    )
    answer = resp.choices[0].message.content.strip()

    # Programmatic attribution: the sources are the files behind the retrieved
    # chunks, regardless of whether the model cited them in prose.
    seen, sources = set(), []
    for c in chunks:
        if c["source"] not in seen:
            seen.add(c["source"])
            sources.append(c["source"])

    return {"answer": answer, "sources": sources, "chunks": chunks, "retrieval_query": retrieval_query}


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "What do students say about Dr. Halvorsen's exams?"
    out = ask(q)
    print("Q:", q)
    print("\nANSWER:\n", out["answer"])
    print("\nSOURCES:", ", ".join(out["sources"]))
