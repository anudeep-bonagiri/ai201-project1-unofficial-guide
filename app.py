"""Gradio query interface for The Unofficial Guide RAG system.

Run:
    python app.py

Opens http://localhost:7860 with semantic / keyword / hybrid search,
optional metadata filters, and multi-turn conversational memory.
"""

import gradio as gr

from src.generate import ask

PROFESSORS = [
    "Any",
    "Dr. Halvorsen",
    "Dr. Okonkwo",
    "Dr. Reyes",
    "Dr. Tanaka",
    "Dr. Adeyemi",
    "Dr. Boudreaux",
    "Dr. Lindqvist",
    "Dr. Patel",
    "Dr. Whitfield",
]

SOURCE_TYPES = ["Any", "RateMyProfessors", "Reddit r/UTSA", "Student Discord"]


def _build_where(professor: str, source_type: str) -> dict | None:
    clauses = []
    if professor and professor != "Any":
        clauses.append({"professor": professor})
    if source_type and source_type != "Any":
        clauses.append({"source_type": source_type})
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def handle_query(
    question: str,
    mode: str,
    professor: str,
    source_type: str,
    history: list[dict],
):
    if not question.strip():
        return "", "", "", history

    where = _build_where(professor, source_type)
    result = ask(question, mode=mode.lower(), where=where, history=history)

    sources = "\n".join(f"• {s}" for s in result["sources"]) or "(none)"
    chunks_preview = "\n\n---\n\n".join(
        f"[{c.get('distance', c.get('rrf', c.get('bm25', '?')))}] {c['source']}\n{c['text'][:350]}"
        for c in result["chunks"]
    )
    if result.get("retrieval_query") and result["retrieval_query"] != question:
        chunks_preview = (
            f"(Retrieval query after follow-up rewrite: {result['retrieval_query']})\n\n"
            + chunks_preview
        )

    history = history + [{"question": question, "answer": result["answer"]}]
    return result["answer"], sources, chunks_preview, history


def clear_history():
    return [], "", "", ""


with gr.Blocks(title="The Unofficial Guide — UTSA CS") as demo:
    gr.Markdown(
        "# The Unofficial Guide\n"
        "Ask questions about UTSA CS professors and courses using student reviews "
        "from RateMyProfessors, r/UTSA, and the CS Discord."
    )

    chat_history = gr.State([])

    with gr.Row():
        with gr.Column(scale=2):
            inp = gr.Textbox(
                label="Your question",
                placeholder="e.g. What do students say about Dr. Halvorsen's exams?",
                lines=2,
            )
        with gr.Column(scale=1):
            mode = gr.Radio(
                ["Semantic", "Keyword", "Hybrid"],
                value="Semantic",
                label="Search mode",
            )

    with gr.Row():
        professor = gr.Dropdown(PROFESSORS, value="Any", label="Filter by professor")
        source_type = gr.Dropdown(SOURCE_TYPES, value="Any", label="Filter by source")

    with gr.Row():
        ask_btn = gr.Button("Ask", variant="primary")
        clear_btn = gr.Button("Clear conversation")

    answer = gr.Textbox(label="Answer", lines=8)
    sources = gr.Textbox(label="Retrieved from", lines=4)
    chunks = gr.Textbox(label="Top retrieved chunks (debug)", lines=10)

    ask_btn.click(
        handle_query,
        inputs=[inp, mode, professor, source_type, chat_history],
        outputs=[answer, sources, chunks, chat_history],
    )
    inp.submit(
        handle_query,
        inputs=[inp, mode, professor, source_type, chat_history],
        outputs=[answer, sources, chunks, chat_history],
    )
    clear_btn.click(clear_history, outputs=[chat_history, answer, sources, chunks])

if __name__ == "__main__":
    demo.launch()
