"""Milestone 3: document ingestion and chunking.

Loads every .txt file in documents/, strips the scraped-page cruft (HTML tags,
nav menus, cookie banners, vote counts, entities), extracts source metadata, and
splits the cleaned text into chunks using a structure-aware strategy.

Run directly to (re)build data/chunks.json and inspect sample chunks:

    python -m src.ingest
"""

import html
import json
import re

from src.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHUNKS_PATH,
    DOCUMENTS_DIR,
    MIN_CHUNK_CHARS,
)

# Lines that are pure boilerplate from the source platforms. These carry no
# domain content, so we drop any line that matches one of these patterns.
BOILERPLATE_PATTERNS = [
    r"^skip to main content",
    r"^we use cookies",
    r"^about community",
    r"^\d+\s*upvotes?\b",
    r"^\d+%\s*upvoted",
    r"helpful\s*\(\d+\)",                       # "Helpful (24) | Not helpful (2) ..."
    r"^\d[\d,]*\s*points?\s*[•·].*reply",       # reddit comment footer
    r"^\[\d+ reactions?\]",
    r"^\[\d+ reaction",
    r"react .* if this helped",
    r"^\[deleted\]",
    r"comment removed by moderator",
    r"^\[pin\]",
    r"^\[\d+ reactions\]",
    r"manage preferences",
]
BOILERPLATE_RE = re.compile("|".join(BOILERPLATE_PATTERNS), re.IGNORECASE)

# Inline fragments to scrub from otherwise-good lines (reddit/discord chrome).
INLINE_NOISE_RE = re.compile(
    r"(•|·)\s*(share|save|hide|report|reply)\b"
    r"|\b(share|save|hide|report)\s*(•|·)"
    r"|\[\d+ reactions?\]"
    r"|today at \d",
    re.IGNORECASE,
)

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t]+")


def clean_text(raw: str) -> str:
    """Strip HTML, decode entities, and remove platform boilerplate lines."""
    text = TAG_RE.sub(" ", raw)          # remove HTML tags
    text = html.unescape(text)           # &amp; -> &, &#39; -> ', &nbsp; -> space
    text = text.replace("\xa0", " ")

    kept = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            kept.append("")              # preserve paragraph breaks
            continue
        if BOILERPLATE_RE.search(stripped):
            continue
        stripped = INLINE_NOISE_RE.sub("", stripped).strip(" |•·")
        # Drop "Tags: ..." lines and bare separators left over after scrubbing.
        if stripped.lower().startswith("tags:"):
            continue
        if stripped and not re.fullmatch(r"[|•·\-\s]+", stripped):
            kept.append(WS_RE.sub(" ", stripped))

    # Collapse runs of blank lines into a single blank line (paragraph break).
    cleaned = "\n".join(kept)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def extract_metadata(filename: str, cleaned: str) -> dict:
    """Pull source type, professor, and course code for later attribution/filtering."""
    if filename.startswith("rmp_"):
        source_type = "RateMyProfessors"
    elif filename.startswith("reddit_"):
        source_type = "Reddit r/UTSA"
    elif filename.startswith("discord_"):
        source_type = "Student Discord"
    else:
        source_type = "other"

    # For RateMyProfessors files, the filename (rmp_<last>_cs<digits>) is the most
    # reliable source of the professor and course. Fall back to the text for the
    # forum threads, which discuss several professors and have no single subject.
    professor = "n/a"
    course = "n/a"
    if filename.startswith("rmp_"):
        parts = filename.replace(".txt", "").split("_")
        if len(parts) >= 3:
            professor = "Dr. " + parts[1].capitalize()
            course = parts[2].upper().replace("CS", "CS ")
    if professor == "n/a":
        prof_match = re.search(r"Professor\s+(Dr\.\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", cleaned)
        professor = prof_match.group(1) if prof_match else "n/a"
    if course == "n/a":
        course_match = re.search(r"\bCS\s?\d{4}\b", cleaned)
        course = course_match.group(0).replace("CS", "CS ").replace("  ", " ") if course_match else "n/a"

    return {
        "source": filename,
        "source_type": source_type,
        "professor": professor,
        "course": course,
    }


def _split_long_block(block: str, size: int, overlap: int) -> list[str]:
    """Sliding-window split for a single block that exceeds the size cap."""
    pieces = []
    start = 0
    while start < len(block):
        end = start + size
        pieces.append(block[start:end].strip())
        if end >= len(block):
            break
        start = end - overlap
    return [p for p in pieces if p]


def chunk_structure_aware(
    cleaned: str,
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
    min_chars: int = MIN_CHUNK_CHARS,
) -> list[str]:
    """Split on paragraph (review/comment) boundaries, then merge/split to size.

    Each review or forum comment is a self-contained opinion, so we treat the
    blank-line-separated paragraph as the base unit. Tiny fragments (a stray
    header line) are merged forward so no chunk is meaningless on its own; blocks
    longer than `size` fall back to an overlapping sliding window so a single
    long comment is not lost.
    """
    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buffer = ""

    for para in paragraphs:
        if len(para) > size:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.extend(_split_long_block(para, size, overlap))
            continue
        candidate = f"{buffer}\n\n{para}".strip() if buffer else para
        if len(candidate) <= size:
            buffer = candidate
        else:
            chunks.append(buffer)
            buffer = para
    if buffer:
        chunks.append(buffer)

    # Merge any leftover sub-minimum chunk into its previous neighbor.
    merged: list[str] = []
    for c in chunks:
        if merged and len(c) < min_chars:
            merged[-1] = f"{merged[-1]}\n\n{c}"
        else:
            merged.append(c)
    return [c.strip() for c in merged if c.strip()]


def chunk_fixed_char(
    cleaned: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Naive fixed-width sliding window. Used as the baseline in the chunking
    strategy comparison (stretch feature) to show why structure-aware is better."""
    text = re.sub(r"\s+", " ", cleaned).strip()
    return _split_long_block(text, size, overlap)


# Registry so the comparison experiment can address strategies by name.
STRATEGIES = {
    "structure_aware": chunk_structure_aware,
    "fixed_char": chunk_fixed_char,
}


def build_chunks(strategy: str = "structure_aware") -> list[dict]:
    """Load, clean, and chunk every document. Returns a list of chunk records."""
    chunker = STRATEGIES[strategy]
    records: list[dict] = []
    files = sorted(DOCUMENTS_DIR.glob("*.txt"))
    if not files:
        raise SystemExit(f"No .txt documents found in {DOCUMENTS_DIR}")

    for path in files:
        raw = path.read_text(encoding="utf-8")
        cleaned = clean_text(raw)
        meta = extract_metadata(path.name, cleaned)
        for i, chunk in enumerate(chunker(cleaned)):
            if not chunk.strip():
                continue
            records.append(
                {
                    "id": f"{path.stem}__{i}",
                    "text": chunk,
                    "chunk_index": i,
                    **meta,
                }
            )
    return records


def main() -> None:
    records = build_chunks("structure_aware")
    CHUNKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHUNKS_PATH.write_text(json.dumps(records, indent=2), encoding="utf-8")

    print(f"Documents processed: {len(list(DOCUMENTS_DIR.glob('*.txt')))}")
    print(f"Total chunks created: {len(records)}")
    lengths = [len(r["text"]) for r in records]
    print(f"Chunk length chars  : min={min(lengths)} "
          f"avg={sum(lengths) // len(lengths)} max={max(lengths)}")
    print(f"Saved to            : {CHUNKS_PATH}")

    print("\n--- 5 sample chunks ---")
    step = max(1, len(records) // 5)
    for r in records[::step][:5]:
        print(f"\n[{r['id']}]  source={r['source']}  prof={r['professor']}  course={r['course']}")
        print(r["text"][:400])


if __name__ == "__main__":
    main()
