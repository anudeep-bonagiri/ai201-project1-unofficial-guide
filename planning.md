# Project 1 Planning: The Unofficial Guide

> Written before pipeline implementation. Updated to reflect stretch features (hybrid search, chunking comparison, metadata filtering, conversational memory).

---

## Domain

**UTSA Computer Science professor and course reviews** — the unofficial knowledge students share about which professors are worth taking, how exams are graded, what projects actually require, and how to sequence courses.

This knowledge is valuable because official UTSA course catalogs list prerequisites and descriptions, but they do not tell you that Halvorsen's CS 3443 exams come from lecture slides (not the textbook), that Reyes's OS projects will consume entire weekends, or that Tanaka's ML elective fills within minutes of registration opening. Students learn this through RateMyProfessors, r/UTSA threads, and Discord servers — scattered across platforms with no unified search.

---

## Documents

| # | Source | Description | URL or location |
|---|--------|-------------|-----------------|
| 1 | RateMyProfessors | Dr. Erik Halvorsen — CS 3443 Application Programming reviews | `documents/rmp_halvorsen_cs3443.txt` (synthetic export mimicking [ratemyprofessors.com](https://www.ratemyprofessors.com) profile) |
| 2 | RateMyProfessors | Dr. Chidi Okonkwo — CS 3343 Analysis of Algorithms reviews | `documents/rmp_okonkwo_cs3343.txt` |
| 3 | RateMyProfessors | Dr. Marisol Reyes — CS 3733 Operating Systems reviews | `documents/rmp_reyes_cs3733.txt` |
| 4 | RateMyProfessors | Dr. Kenji Tanaka — CS 4783 Machine Learning reviews | `documents/rmp_tanaka_cs4783.txt` |
| 5 | RateMyProfessors | Dr. Samuel Adeyemi — CS 3853 Computer Architecture reviews | `documents/rmp_adeyemi_cs3853.txt` |
| 6 | RateMyProfessors | Dr. Camille Boudreaux — CS 1713 Intro to Programming reviews | `documents/rmp_boudreaux_cs1713.txt` |
| 7 | RateMyProfessors | Dr. Anna Lindqvist — CS 3723 Programming Languages reviews | `documents/rmp_lindqvist_cs3723.txt` |
| 8 | RateMyProfessors | Dr. Anika Patel — CS 2123 Data Structures reviews | `documents/rmp_patel_cs2123.txt` |
| 9 | RateMyProfessors | Dr. Dana Whitfield — CS 4173 Computer Security reviews | `documents/rmp_whitfield_cs4173.txt` |
| 10 | Reddit r/UTSA | Thread: "CS 3443: Halvorsen or the other section?" | `documents/reddit_halvorsen_section_compare.txt` (r/UTSA scheduling thread) |
| 11 | Reddit r/UTSA | Thread: "Best CS electives for Fall 2026?" | `documents/reddit_best_cs_electives.txt` |
| 12 | Reddit r/UTSA | Thread: CS course sequencing and prereq planning | `documents/reddit_course_sequencing.txt` |
| 13 | Reddit r/UTSA | Thread: "Is a CS degree at UTSA worth it?" | `documents/reddit_cs_degree_worth_it.txt` |
| 14 | UTSA CS Student Discord | Pinned #cs3443-help group project survival guide | `documents/discord_cs3443_project_guide.txt` |

---

## Chunking Strategy

**Chunk size:** 500 characters (target maximum per chunk)

**Overlap:** 80 characters (used only when a single review/comment exceeds 500 chars and must be split with a sliding window)

**Reasoning:**

My corpus is almost entirely short, self-contained student reviews and forum comments — typically one paragraph each (150–400 characters). The natural unit of meaning is a single review, not an arbitrary 500-character window.

I use a **structure-aware** strategy: split on blank-line paragraph boundaries (each review/comment block), merge fragments shorter than 120 characters into their neighbor so no chunk is a meaningless header fragment, and only apply the 80-character overlap sliding window when one block exceeds 500 characters. This keeps each chunk as one complete student opinion with enough context to answer a question on its own.

Fixed 500-character windows would cut mid-sentence through reviews and merge unrelated opinions — I tested both approaches in the stretch comparison and structure-aware won on semantic coherence for review-shaped text.

---

## Retrieval Approach

**Embedding model:** `all-MiniLM-L6-v2` via sentence-transformers (runs locally, no API key)

**Top-k:** 4 chunks per query

**Production tradeoff reflection:**

For a production deployment with real UTSA students, I would weigh:

- **Accuracy on domain-specific text:** MiniLM is fast but general-purpose; a larger model like `e5-large-v2` or an API model (OpenAI `text-embedding-3-small`) may better match professor nicknames and course codes to review content.
- **Cost and latency:** MiniLM runs on CPU in ~100ms for 65 chunks; API embeddings add per-query cost but scale to millions of chunks.
- **Context length:** Some forum threads are long; models with 8k+ token limits let you embed whole threads without splitting.
- **Multilingual support:** UTSA has many bilingual students; `multilingual-e5` would matter if we added Spanish-language Discord posts.
- **Local vs. API:** Local keeps student review data private (important for a campus tool); API simplifies ops but sends data off-campus.

---

## Evaluation Plan

| # | Question | Expected answer |
|---|----------|-----------------|
| 1 | What do students say about Dr. Halvorsen's exams in CS 3443? | Exams come straight from lecture slides, not the textbook. The midterm is curved; the final is NOT curved. Attendance matters because he tests concepts only mentioned in lecture. |
| 2 | Which CS professor relies heavily on the CLRS textbook? | Dr. Chidi Okonkwo for CS 3343. He lectures directly from CLRS (Cormen, Introduction to Algorithms) and problem sets map to chapters — students need to actually read the book. |
| 3 | What advice do students give for surviving Dr. Reyes's Operating Systems class? | Start each of the four C/pthreads projects the day it drops; do not wait. The autograder is strict with almost no partial credit. The class is very hard but you learn real OS concepts. |
| 4 | How much of the final grade is the CS 3443 group project worth? | 25% of the final grade, in teams of 4. It is a Java desktop GUI app with three graded checkpoints across the semester. |
| 5 | What do students recommend for registering for CS 4783 Machine Learning? | Register the instant your registration window opens — the class fills within minutes. Have linear algebra and basic statistics completed first; Tanaka moves quickly through the math. |

---

## Anticipated Challenges

1. **Chunk boundary splits on long forum threads:** Reddit threads have nested replies. If a high-value answer spans multiple short comments, structure-aware chunking may isolate the question from the answer, hurting retrieval for "advice" queries that depend on context from the OP.

2. **Semantic confusion between similar topics:** Multiple professors have "exams are hard" or "curve" language. A query about "Is the CS 3443 project curved?" may retrieve Patel's data-structures curve discussion (wrong course) because the embedding model matches "curved" + "project/exams" without strong course-code signal in the query.

3. **Professor nickname / acronym mismatch:** Students say "Halvorsen" but embeddings may not strongly link "CLRS textbook" to Okonkwo if a different Okonkwo review that mentions "CLRS readings" in passing ranks higher than the review that explicitly names the textbook.

---

## Architecture

```mermaid
flowchart LR
    A["documents/*.txt"] --> B["ingest.py\nclean + chunk"]
    B --> C["data/chunks.json"]
    C --> D["embed_store.py\nall-MiniLM-L6-v2"]
    D --> E["ChromaDB\nchroma_db/"]
    F["User query"] --> G["retrieve.py\nsemantic / BM25 / hybrid"]
    E --> G
    G --> H["generate.py\nGroq llama-3.3-70b"]
    H --> I["app.py\nGradio UI"]
```

| Stage | Tool |
|-------|------|
| Document Ingestion | `src/ingest.py` — regex cleaning, paragraph splitting |
| Chunking | Structure-aware splitter (500 char cap, 80 overlap) |
| Embedding + Vector Store | `all-MiniLM-L6-v2` + ChromaDB (cosine) |
| Retrieval | Semantic search + BM25 (`rank-bm25`) + RRF hybrid |
| Generation | Groq `llama-3.3-70b-versatile` with grounding prompt |

---

## AI Tool Plan

**Milestone 3 — Ingestion and chunking:**

- **Tool:** Cursor (Claude)
- **Input:** Documents section, Chunking Strategy section, architecture diagram, project Milestone 3 requirements
- **Expected output:** `src/ingest.py` with `clean_text()`, `chunk_structure_aware()`, and `build_chunks()`
- **Verification:** Run `python -m src.ingest`, inspect 5 sample chunks for HTML artifacts, fragments, and self-contained meaning; confirm ~65 chunks across 14 documents

**Milestone 4 — Embedding and retrieval:**

- **Tool:** Cursor (Claude)
- **Input:** Retrieval Approach section, diagram, ChromaDB + sentence-transformers requirements
- **Expected output:** `src/embed_store.py` and `src/retrieve.py` with semantic search, BM25, hybrid RRF, and metadata filtering
- **Verification:** Run `python -m src.retrieve` on 3 evaluation queries; confirm top distances below 0.5 for on-topic questions

**Milestone 5 — Generation and interface:**

- **Tool:** Cursor (Claude)
- **Input:** Grounding requirements, Groq setup, Gradio skeleton from project instructions
- **Expected output:** `src/generate.py` with strict system prompt + programmatic source attribution; `app.py` Gradio UI
- **Verification:** Ask an in-scope and out-of-scope question; confirm refusal phrase and source list appear

**Stretch features (implemented after core pipeline):**

- Hybrid search: reciprocal rank fusion in `Retriever.hybrid()`
- Chunking comparison: `chunk_fixed_char()` baseline in `ingest.py`
- Metadata filtering: ChromaDB `where` clause on professor/source_type in `app.py`
- Conversational memory: `_condense_followup()` rewrites follow-up questions using prior turns
