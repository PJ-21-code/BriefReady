"""Evaluate BriefReady extraction accuracy against tests/sample_requests.json using the real Gemini API.

Run from backend/:
    .venv\\Scripts\\python.exe scripts\\eval_accuracy.py
Never edits sample_requests.json and never prints GEMINI_API_KEY.
"""

from pathlib import Path
import json
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.seed import SEED_CHECKLIST_ITEMS, SEED_VAGUE_TERMS
from app.services.extractor import extract_items
from app.services.rules import ChecklistItemSpec, VagueTermSpec, apply_rules


def main() -> int:
    settings = get_settings()
    if not settings.gemini_api_key.strip():
        print("Error: GEMINI_API_KEY is not set in backend/.env or the environment.")
        return 1

    samples_path = BACKEND_DIR / "tests" / "sample_requests.json"
    samples = json.loads(samples_path.read_text(encoding="utf-8"))

    vague_specs = [
        VagueTermSpec(
            term=str(r["term"]),
            question=str(r["question"]),
            options=tuple(r["options"]),  # type: ignore[arg-type]
        )
        for r in SEED_VAGUE_TERMS
    ]
    checklist_specs = [
        ChecklistItemSpec(
            key=str(r["key"]),
            label=str(r["label"]),
            question=str(r["question"]),
            priority=int(r["priority"]),  # type: ignore[arg-type]
        )
        for r in SEED_CHECKLIST_ITEMS
    ]
    label_to_key = {c.label.lower(): c.key for c in checklist_specs}

    ai_calls = 0
    fallback_calls = 0
    total_quotes = 0
    valid_quotes = 0
    missing_hits = 0
    missing_total = 0
    unclear_hits = 0
    unclear_total = 0
    confirmed_topic_hits = 0
    confirmed_topic_total = 0

    print(f"Evaluating {len(samples)} sample requests with model={settings.gemini_model}...\n")

    for sample in samples:
        text = sample["text"]
        outcome = extract_items(
            request_text=text,
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
        if outcome.mode == "ai":
            ai_calls += 1
        else:
            fallback_calls += 1

        result = apply_rules(text, outcome.items, vague_specs, checklist_specs, mode=outcome.mode)

        for item in result.items:
            if item.label in ("Confirmed", "Unclear"):
                total_quotes += 1
                if (
                    item.start is not None
                    and item.end is not None
                    and text[item.start : item.end] == item.quote
                ):
                    valid_quotes += 1

        actual_missing_keys = set()
        for item in result.items:
            if item.label == "Missing":
                label_part = item.text.split(":", 1)[0].strip().lower()
                if label_part in label_to_key:
                    actual_missing_keys.add(label_to_key[label_part])

        actual_unclear_quotes = {i.quote.strip().lower() for i in result.items if i.label == "Unclear"}

        exp_missing = set(sample["expected_missing_keys"])
        exp_unclear = {t.lower() for t in sample["expected_unclear_terms"]}
        exp_confirmed = set(sample["expected_confirmed_topics"])
        all_keys = {c.key for c in checklist_specs}
        actual_covered = all_keys - actual_missing_keys

        m_hit = len(exp_missing & actual_missing_keys)
        u_hit = sum(1 for t in exp_unclear if any(t in q for q in actual_unclear_quotes))
        c_hit = len(exp_confirmed & actual_covered)

        missing_hits += m_hit
        missing_total += len(exp_missing)
        unclear_hits += u_hit
        unclear_total += len(exp_unclear)
        confirmed_topic_hits += c_hit
        confirmed_topic_total += len(exp_confirmed)

        print(
            f"#{sample['id']:02d} [{result.mode:5s}] "
            f"confirmed={c_hit}/{len(exp_confirmed)} "
            f"unclear={u_hit}/{len(exp_unclear)} "
            f"missing={m_hit}/{len(exp_missing)}"
        )

    def pct(hit: int, total: int) -> str:
        return f"{(hit / total * 100):.1f}%" if total else "N/A"

    print("\n--- Summary ---")
    print(f"AI responses:            {ai_calls}/{len(samples)} (fallbacks: {fallback_calls})")
    print(f"Valid quote spans:       {valid_quotes}/{total_quotes} ({pct(valid_quotes, total_quotes)})")
    print(f"Confirmed topic recall:  {confirmed_topic_hits}/{confirmed_topic_total} ({pct(confirmed_topic_hits, confirmed_topic_total)})")
    print(f"Unclear term recall:     {unclear_hits}/{unclear_total} ({pct(unclear_hits, unclear_total)})")
    print(f"Missing key recall:      {missing_hits}/{missing_total} ({pct(missing_hits, missing_total)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
