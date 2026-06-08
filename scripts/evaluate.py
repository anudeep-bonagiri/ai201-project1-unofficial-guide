"""Run all 5 evaluation questions and print results for the README.

Usage:
    python scripts/evaluate.py

Requires GROQ_API_KEY in .env (free at https://console.groq.com).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.generate import ask  # noqa: E402

EVAL_QUESTIONS = [
    {
        "question": "What do students say about Dr. Halvorsen's exams in CS 3443?",
        "expected": (
            "Exams come straight from lecture slides, not the textbook. "
            "The midterm is curved; the final is NOT curved. Attendance matters."
        ),
    },
    {
        "question": "Which CS professor relies heavily on the CLRS textbook?",
        "expected": (
            "Dr. Chidi Okonkwo for CS 3343 (Analysis of Algorithms). "
            "He lectures from CLRS and problem sets map to chapters."
        ),
    },
    {
        "question": "What advice do students give for surviving Dr. Reyes's Operating Systems class?",
        "expected": (
            "Start each of the four C/pthreads projects the day it drops; "
            "the autograder is strict with little partial credit."
        ),
    },
    {
        "question": "How much of the final grade is the CS 3443 group project worth?",
        "expected": "25% of the final grade, in teams of 4.",
    },
    {
        "question": "What do students recommend for registering for CS 4783 Machine Learning?",
        "expected": (
            "Register the instant your window opens — the class fills within minutes. "
            "Have linear algebra and statistics done first."
        ),
    },
]


def main() -> None:
    results = []
    for i, item in enumerate(EVAL_QUESTIONS, 1):
        print(f"\n{'='*60}\nQ{i}: {item['question']}")
        out = ask(item["question"])
        print(f"\nExpected: {item['expected']}")
        print(f"\nAnswer:\n{out['answer']}")
        print(f"\nSources: {', '.join(out['sources'])}")
        print("\nRetrieved chunks:")
        for c in out["chunks"]:
            score = c.get("distance", c.get("rrf", ""))
            print(f"  [{score}] {c['source']}: {c['text'][:120]}...")
        results.append({**item, **out})

    out_path = ROOT / "data" / "eval_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
