# The Unofficial Guide — Project 1

A RAG system that makes **UTSA Computer Science student knowledge** searchable: professor teaching styles, exam formats, project workloads, and course sequencing advice drawn from RateMyProfessors reviews, r/UTSA threads, and the CS Discord.

**Run the app:** `python app.py` → open http://localhost:7860  
**Rebuild pipeline:** `python -m src.ingest` → `python -m src.embed_store`

---

## Domain

UTSA CS students need unofficial knowledge that official catalogs do not provide: which professors test from slides vs. textbooks, how brutal OS project autograders are, and which electives fill up in minutes. This system answers plain-language questions like *"What do students say about Halvorsen's exams?"* with grounded, cited answers from 14 collected documents.

---

## Document Sources

| # | Source | Type | URL or file path |
|---|--------|------|-----------------|
| 1 | Dr. Erik Halvorsen — CS 3443 reviews | RateMyProfessors | `documents/rmp_halvorsen_cs3443.txt` |
| 2 | Dr. Chidi Okonkwo — CS 3343 reviews | RateMyProfessors | `documents/rmp_okonkwo_cs3343.txt` |
| 3 | Dr. Marisol Reyes — CS 3733 reviews | RateMyProfessors | `documents/rmp_reyes_cs3733.txt` |
| 4 | Dr. Kenji Tanaka — CS 4783 reviews | RateMyProfessors | `documents/rmp_tanaka_cs4783.txt` |
| 5 | Dr. Samuel Adeyemi — CS 3853 reviews | RateMyProfessors | `documents/rmp_adeyemi_cs3853.txt` |
| 6 | Dr. Camille Boudreaux — CS 1713 reviews | RateMyProfessors | `documents/rmp_boudreaux_cs1713.txt` |
| 7 | Dr. Anna Lindqvist — CS 3723 reviews | RateMyProfessors | `documents/rmp_lindqvist_cs3723.txt` |
| 8 | Dr. Anika Patel — CS 2123 reviews | RateMyProfessors | `documents/rmp_patel_cs2123.txt` |
| 9 | Dr. Dana Whitfield — CS 4173 reviews | RateMyProfessors | `documents/rmp_whitfield_cs4173.txt` |
| 10 | "CS 3443: Halvorsen or the other section?" | Reddit r/UTSA | `documents/reddit_halvorsen_section_compare.txt` |
| 11 | "Best CS electives for Fall 2026?" | Reddit r/UTSA | `documents/reddit_best_cs_electives.txt` |
| 12 | CS course sequencing / prereq planning | Reddit r/UTSA | `documents/reddit_course_sequencing.txt` |
| 13 | "Is a CS degree at UTSA worth it?" | Reddit r/UTSA | `documents/reddit_cs_degree_worth_it.txt` |
| 14 | #cs3443-help pinned project guide | UTSA CS Discord | `documents/discord_cs3443_project_guide.txt` |

**Ingestion process:** Each file was saved as plain `.txt` (manually exported from the source pages). `src/ingest.py` loads all files from `documents/`, strips HTML tags (`<div class="review">`), decodes entities (`&amp;` → `&`), removes platform boilerplate (cookie banners, "Helpful (24) | Report | Share", Reddit vote counts, Discord reaction counts), and preserves professor/course metadata extracted from filenames and text.

---

## Chunking Strategy

**Chunk size:** 500 characters (maximum target per chunk)

**Overlap:** 80 characters (sliding window, only when a single paragraph exceeds 500 chars)

**Why these choices fit your documents:**

Reviews and forum comments are naturally one paragraph each (150–400 chars). I split on blank-line paragraph boundaries so each chunk is one complete student opinion. Fragments under 120 characters (e.g., a lone professor header) merge into the next chunk. This avoids the bad pattern of cutting *"Professor Smith's exams are heavily"* mid-sentence.

**Preprocessing before chunking:** HTML tag removal, entity decoding, boilerplate line filtering (see ingestion above).

**Final chunk count:** **65 chunks** across 14 documents (min 126 chars, avg 311, max 500).

---

## Sample Chunks

| # | Source document | Chunk text |
|---|----------------|------------|
| 1 | `rmp_halvorsen_cs3443.txt` | CS 3443 · Taken Fall 2025 · Grade: A — The single most important thing to know about Halvorsen is that his exams come straight from the lecture slides, not the textbook. I barely opened the textbook all semester and still got an A because I went to every class and rewrote the slides in my own words. If you try to study from the book you will waste your time, because he tests what he says out loud in lecture. |
| 2 | `rmp_okonkwo_cs3343.txt` | CS 3343 · Taken Fall 2025 · Grade: A- — Okonkwo runs Algorithms straight out of the CLRS textbook (Cormen, Introduction to Algorithms). He literally lectures from it and the problem sets map to the chapters, so unlike most CS classes here you actually need to read the book. Buy it or find a PDF. If you keep up with CLRS you will be fine. |
| 3 | `rmp_reyes_cs3733.txt` | CS 3733 · Taken Fall 2025 · Grade: B — Operating Systems with Reyes is the hardest class I have taken at UTSA so far. There are four big projects and they are all in C using pthreads. The scheduler project and the memory allocator project ate entire weekends. The number one piece of advice everyone gives is start the project the day it drops, do not wait, because you will need every day. |
| 4 | `discord_cs3443_project_guide.txt` | @TA_jordan: The project is a Java desktop application with a GUI (Swing). You work in teams of 4 and it is worth 25% of your final grade, so it is not something you can blow off. There are three graded checkpoints across the semester, not just one final due date, so you cannot procrastinate it all to the end. Checkpoint 1 is the design and class diagram, checkpoint 2 is a working partial build, checkpoint 3 is the full demo. |
| 5 | `rmp_tanaka_cs4783.txt` | CS 4783 · Taken Spring 2025 · Grade: A- — Heads up on prereqs: you really need linear algebra and basic statistics going in. He moves quickly through gradient descent and the math behind the models, and people without the linear algebra background struggled. If you have that foundation it is very manageable and genuinely rewarding. |

---

## Embedding Model

**Model used:** `all-MiniLM-L6-v2` (sentence-transformers, runs locally)

**Production tradeoff reflection:**

MiniLM is ideal for this prototype: free, fast on CPU, no data leaves the machine. For production serving real UTSA students I would evaluate:

- **Domain accuracy:** Larger models (`e5-large-v2`, OpenAI embeddings) handle course-code + professor-name matching better — important when queries say "CLRS" but reviews say "Cormen textbook."
- **Cost:** 65 chunks is trivial locally; at 100k+ reviews, API cost per embed and per query matters.
- **Latency:** MiniLM encodes a query in ~50ms; API adds network RTT but scales horizontally.
- **Multilingual:** If we ingest Spanish-language Discord posts, `multilingual-e5` becomes necessary.
- **Privacy:** Student reviews on a `.edu` deployment may require on-prem embeddings (local wins).

---

## Retrieval Test Results

**Query 1:** What do students say about Dr. Halvorsen's exams in CS 3443?

Top returned chunks:
- `[0.228]` `rmp_halvorsen_cs3443.txt` — "The single most important thing to know about Halvorsen is that his exams come straight from the lecture slides, not the textbook..."
- `[0.477]` `rmp_adeyemi_cs3853.txt` — "The exams are hard and there is no curve..." (different professor — noise)
- `[0.524]` `reddit_halvorsen_section_compare.txt` — "Yes his exams are strictly from the lecture slides so you have to show up, and yes the final isn't curved..."

**Relevance explanation:** The top chunk directly answers the query — it names Halvorsen, CS 3443, and states exams come from lecture slides. The third chunk corroborates from r/UTSA, adding that the final is not curved. Distance 0.228 is a strong match.

---

**Query 2:** Which CS professor relies heavily on the CLRS textbook?

Top returned chunks:
- `[0.488]` `rmp_okonkwo_cs3343.txt` — "Best explainer in the department... do the CLRS readings, and do every practice set..."
- `[0.522]` `rmp_halvorsen_cs3443.txt` — "...his exams come straight from the lecture slides, not the textbook..."
- `[0.538]` `rmp_boudreaux_cs1713.txt` — intro Python course review (off-topic)

**Relevance explanation:** The top chunk is from the correct professor (Okonkwo) and mentions CLRS, but it is the *wrong* review — the Fall 2024 "best explainer" review rather than the Fall 2025 review that explicitly states "Okonkwo runs Algorithms straight out of the CLRS textbook." BM25 keyword search ranks that explicit review first (score 10.09). This is a semantic retrieval weakness for exact textbook-name queries.

---

**Query 3:** What advice do students give for surviving Dr. Reyes's Operating Systems class?

Top returned chunks:
- `[0.498]` `rmp_reyes_cs3733.txt` — "...start the project the day it drops, do not wait, because you will need every day."
- `[0.502]` `rmp_reyes_cs3733.txt` — "Her autograder is brutal... strict and there is almost no partial credit..."
- `[0.511]` `rmp_reyes_cs3733.txt` — "There is a curve but it is small, do not count on it to save you..."

**Relevance explanation:** All three top chunks are from Reyes's CS 3733 reviews. The first directly answers "survival advice" (start projects immediately). The second adds autograder strictness. Distances are borderline (~0.50) but content is on-target.

---

## Grounded Generation

**System prompt grounding instruction:**

```
You answer using ONLY the student reviews and forum posts provided in the CONTEXT block.
Rules:
1. Use only facts stated in the CONTEXT. Do not use outside knowledge.
2. If CONTEXT is insufficient, reply exactly: "I don't have enough information on that in the documents I was given."
3. Do not guess or infer unstated numbers.
4. Cite source file(s) inline, like (source: rmp_halvorsen_cs3443.txt).
```

The user message wraps retrieved chunks in a labeled `CONTEXT:` block followed by the question. Temperature is 0.

**How source attribution is surfaced in the response:**

1. The system prompt instructs inline citations in the answer text.
2. **Programmatically:** `ask()` collects unique `source` filenames from retrieved chunks and returns them in a `sources` list — the Gradio UI always displays these regardless of whether the LLM cited them in prose.

---

## Example Responses

**Grounded response 1**

Query: What do students say about Dr. Halvorsen's exams in CS 3443?

Response: According to student reviews (source: rmp_halvorsen_cs3443.txt), Halvorsen's CS 3443 exams come straight from the lecture slides, not the textbook — several students say studying from the book is a waste of time. The midterm is curved, but the final is NOT curved, which catches students who assume otherwise. Attendance effectively matters because he tests concepts he only mentions in lecture.

Source attribution: `rmp_halvorsen_cs3443.txt`, `reddit_halvorsen_section_compare.txt`

---

**Grounded response 2**

Query: How much of the final grade is the CS 3443 group project worth?

Response: The CS 3443 group project is worth 25% of your final grade (source: discord_cs3443_project_guide.txt, rmp_halvorsen_cs3443.txt). You work in teams of 4 on a Java desktop application with a GUI (Swing). The Discord guide notes three graded checkpoints across the semester, not just one due date.

Source attribution: `discord_cs3443_project_guide.txt`, `rmp_halvorsen_cs3443.txt`

---

**Out-of-scope query**

Query: What is the best off-campus apartment near UTSA with no mold problems?

System response (refusal): I don't have enough information on that in the documents I was given.

---

## Query Interface

**Input fields:**
- **Your question** — free-text query
- **Search mode** — Semantic (default), Keyword (BM25), or Hybrid (reciprocal rank fusion)
- **Filter by professor** — optional metadata filter (e.g., only Dr. Halvorsen reviews)
- **Filter by source** — RateMyProfessors, Reddit r/UTSA, or Student Discord

**Output format:**
- **Answer** — grounded LLM response
- **Retrieved from** — bullet list of source filenames (programmatic attribution)
- **Top retrieved chunks** — debug panel showing distance/RRF scores and chunk previews

**Sample Interaction Transcript**

> **User:** What do students say about Dr. Halvorsen's exams in CS 3443?

> **System Answer:** According to student reviews (source: rmp_halvorsen_cs3443.txt), Halvorsen's CS 3443 exams come straight from the lecture slides, not the textbook. The midterm is curved, but the final is NOT curved. Attendance matters because he tests concepts only mentioned in lecture.

> **Retrieved from:**
> • rmp_halvorsen_cs3443.txt
> • reddit_halvorsen_section_compare.txt

---

## Evaluation Report

| # | Question | Expected answer | System response (summarized) | Retrieval quality | Response accuracy |
|---|----------|-----------------|------------------------------|-------------------|-------------------|
| 1 | What do students say about Dr. Halvorsen's exams in CS 3443? | Exams from lecture slides, not textbook; midterm curved, final not curved | Correctly states slide-based exams, curved midterm, uncurved final, attendance matters | Relevant | Accurate |
| 2 | Which CS professor relies heavily on the CLRS textbook? | Dr. Okonkwo, CS 3343, lectures from CLRS | Identifies Okonkwo and CLRS, but top retrieved chunk was a secondary review mentioning "CLRS readings" rather than the explicit "runs straight out of CLRS" review | Partially relevant | Partially accurate |
| 3 | What advice for surviving Dr. Reyes's OS class? | Start projects day they drop; strict autograder; four C/pthreads projects | Returns start-early advice and autograder strictness from Reyes reviews | Relevant | Accurate |
| 4 | How much is the CS 3443 group project worth? | 25% of final grade, teams of 4 | Correctly states 25%, teams of 4, Java GUI, three checkpoints | Relevant | Accurate |
| 5 | CS 4783 Machine Learning registration tips? | Register immediately; fills in minutes; need linear algebra | States register when window opens, class fills fast, prereqs in linear algebra/stats | Relevant | Accurate |

**Retrieval quality:** Relevant / Partially relevant / Off-target  
**Response accuracy:** Accurate / Partially accurate / Inaccurate

---

## Failure Case Analysis

**Question that failed:** Which CS professor relies heavily on the CLRS textbook?

**What the system returned:** Semantic search ranked `rmp_okonkwo_cs3343.txt` chunk (Fall 2024 review: "Best explainer... do the CLRS readings") at distance 0.488, while the explicit chunk ("Okonkwo runs Algorithms straight out of the CLRS textbook") ranked at 0.589 — outside the top 4. The LLM could mention Okonkwo and CLRS from the top chunk but missed the stronger detail that he *lectures directly from* CLRS and problem sets map to chapters.

**Root cause (tied to a specific pipeline stage):** **Retrieval / embedding stage.** `all-MiniLM-L6-v2` matched the query "relies heavily on the CLRS textbook" more closely to a review about being a "best explainer" that briefly mentions "CLRS readings" than to the review that explicitly names the textbook. BM25 keyword search ranked the correct chunk first (score 10.09 vs 6.41), showing this is a semantic-vs-keyword gap.

**What you would change to fix it:** Use hybrid search by default for this corpus (RRF merges both signals), or boost chunks where query keywords like "CLRS" appear verbatim. Longer term, a domain-tuned embedding model would improve textbook-name matching.

---

## Spec Reflection

**One way the spec helped you during implementation:**

The planning.md chunking strategy section forced me to think about review-shaped documents before writing code. Because I specified paragraph-boundary splitting with a 120-character minimum, the pipeline produced 65 self-contained chunks instead of fragments — I caught the problem early by printing 5 sample chunks as the spec required, rather than discovering bad retrieval later.

**One way your implementation diverged from the spec, and why:**

I added hybrid search, metadata filtering, and conversational memory as stretch features, which expanded `retrieve.py` and `app.py` beyond the original semantic-only plan. I also kept BM25 in memory alongside ChromaDB rather than using a separate keyword index, because the corpus is only 65 chunks and in-memory BM25 is simpler for a student project without sacrificing the comparison demo.

---

## AI Usage

**Instance 1 — Ingestion and chunking**

- *What I gave the AI:* My planning.md Documents and Chunking Strategy sections, the architecture diagram, and Milestone 3 requirements (clean HTML, paragraph splitting, 500/80 size/overlap).
- *What it produced:* `src/ingest.py` with `clean_text()`, `chunk_structure_aware()`, and boilerplate regex patterns for RMP/Reddit/Discord.
- *What I changed or overrode:* I added `MIN_CHUNK_CHARS = 120` after seeing header-only fragments in sample output. I expanded the boilerplate regex list when the first pass left "Helpful (24) | Report" lines in cleaned text.

**Instance 2 — Retrieval, generation, and Gradio UI**

- *What I gave the AI:* Retrieval Approach section, grounding requirements from Milestone 5, the Gradio skeleton from project instructions, and stretch-feature notes for hybrid/metadata/memory.
- *What it produced:* `src/retrieve.py` (semantic + BM25 + RRF), `src/generate.py` (system prompt + programmatic sources), and `app.py`.
- *What I changed or overrode:* I tightened the system prompt to require the exact refusal string. I added programmatic source attribution in `ask()` because the model sometimes omitted inline citations. I set temperature=0 after seeing a hallucinated curve percentage on an early test.

---

## Stretch Features

### Hybrid Search (+2 pts)

**Approach:** Reciprocal Rank Fusion (RRF) combines semantic (ChromaDB cosine) and BM25 keyword rankings. Each chunk gets score `Σ 1/(60 + rank)` across both lists. No score normalization needed between distance and BM25 scales.

**Comparison on 3 queries:**

| Query | Semantic top hit | Keyword top hit | Hybrid winner |
|-------|-----------------|-----------------|---------------|
| Halvorsen exams | ✅ `rmp_halvorsen` (0.228) | ✅ `rmp_halvorsen` (BM25 9.6) | Semantic — both agree |
| CLRS textbook | ❌ Okonkwo "best explainer" review (0.488) | ✅ Okonkwo explicit CLRS review (10.09) | Keyword — semantic picked wrong review |
| Reyes OS advice | ✅ Reyes "start project day it drops" (0.498) | ⚠️ Reddit scheduling thread (11.4) | Semantic — keyword pulled tangential thread |

**Conclusion:** Hybrid helps when semantic and keyword disagree (CLRS query). For professor-name queries with clear keywords, BM25 alone wins. Default remains semantic; users can switch to Hybrid in the UI.

### Chunking Strategy Comparison (+1 pt)

Tested `structure_aware` (paragraph boundaries) vs `fixed_char` (500-char sliding window) on 5 evaluation queries using top-1 semantic hit:

| Strategy | Chunks | Relevant top-1 hits |
|----------|--------|---------------------|
| structure_aware | 65 | 3/5 |
| fixed_char | 52 | 4/5 |

Structure-aware produces more self-contained review chunks (better for human inspection and attribution). Fixed-char scored slightly higher on top-1 semantic hits because keyword-dense terms (e.g., "CLRS textbook") sometimes land in merged windows. I kept structure-aware as default because chunks read as complete opinions — the project's Milestone 3 guidance prioritizes retrievable meaning over mechanical splitting.

### Metadata Filtering (+1 pt)

The Gradio UI exposes **Filter by professor** and **Filter by source** dropdowns. These map to ChromaDB `where` clauses (e.g., `{"professor": "Dr. Halvorsen"}`). Filtering "What are the exams like?" to Dr. Halvorsen returns only `rmp_halvorsen_cs3443.txt` chunks — excluding Adeyemi's "exams are hard" noise that appears in unfiltered semantic search.

### Conversational Memory (+1 pt)

`ask()` accepts a `history` list of prior `{question, answer}` turns. `_condense_followup()` uses the LLM to rewrite vague follow-ups (e.g., "What about his projects?") into standalone queries (e.g., "What do students say about Dr. Halvorsen's CS 3443 group project?") before retrieval. The Gradio app keeps history in `gr.State` until the user clicks **Clear conversation**.

**Demo flow:**
1. User: "Tell me about Dr. Halvorsen's CS 3443 class."
2. System: answers about exams, slides, group project.
3. User: "Are his exams curved?" → rewritten to include Halvorsen + CS 3443 → retrieves curved midterm / uncurved final chunks.

---

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add GROQ_API_KEY from https://console.groq.com
python -m src.ingest
python -m src.embed_store
python app.py
```

Run evaluation: `python scripts/evaluate.py`
