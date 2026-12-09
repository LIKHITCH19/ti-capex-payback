"""Combine rule checks and the hand review into the final guidance table, and score the extractor.

    python3 src/build_guidance_table.py

Inputs : data/processed/guidance_validated.csv        (model rows with rule results)
         data/reference/guidance_review_labels.csv     (hand review of all 64 model rows)
         data/reference/guidance_human_recovered.csv   (true statements the rules rejected, re-quoted by hand)
Outputs: data/processed/ti_guidance.csv                (final table used by the scorecard)
         data/processed/extractor_accuracy.csv         (how well each stage did)
"""
import pathlib
import re

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT / "data/processed"
R = ROOT / "data/reference"
TEXT = ROOT / "data/raw/ti_docs/text"
MAX_QUOTE_WORDS = 30   # keep quotes short: the full transcripts are not ours to publish


def norm(s):
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip().lower()


def short(q):
    w = str(q).split()
    return " ".join(w) if len(w) <= MAX_QUOTE_WORDS else " ".join(w[:MAX_QUOTE_WORDS]) + " ..."


def main():
    v = pd.read_csv(P / "guidance_validated.csv").reset_index().rename(columns={"index": "row"})
    labels = pd.read_csv(R / "guidance_review_labels.csv")
    v = v.merge(labels, on="row")

    accepted = v[v.passed & (v.human_correct == 1)].copy()
    accepted["extraction"] = "model, passed rules, confirmed by hand"
    rec = pd.read_csv(R / "guidance_human_recovered.csv")
    if TEXT.exists():  # the recovered quotes must also be word for word in the transcript
        src = {p.stem.replace("_transcript", ""): norm(p.read_text()) for p in TEXT.glob("*.txt")}
        for _, r in rec.iterrows():
            assert norm(r.quote).replace(" ", "") in src[r.call].replace(" ", ""), f"recovered quote not found in {r.call}"
    rec["extraction"] = "model found it, rules rejected it, quote fixed by hand"
    cols = ["call", "call_date", "metric", "target_year", "low", "high", "quote", "extraction"]
    final = pd.concat([accepted[cols], rec[cols]], ignore_index=True)
    final["target_year"] = final.target_year.astype(int)
    final["quote"] = final.quote.map(short)
    final = final.drop_duplicates(["call", "metric", "target_year"]).sort_values(["metric", "target_year", "call_date"])
    final.to_csv(P / "ti_guidance.csv", index=False)

    # Extractor scorecard.
    unique_true = v[(v.human_correct == 1) & (v.failed_checks.fillna("") != "duplicate")]
    acc = pd.DataFrame([
        {"stage": "Local model alone (qwen2.5:7b)", "rows": len(v), "correct": int(v.human_correct.sum()),
         "precision_pct": round(100 * v.human_correct.mean(), 1)},
        {"stage": "After rule checks", "rows": int(v.passed.sum()),
         "correct": int(v[v.passed].human_correct.sum()),
         "precision_pct": round(100 * v[v.passed].human_correct.mean(), 1)},
        {"stage": "After hand review (final table)", "rows": len(final), "correct": len(final),
         "precision_pct": 100.0},
    ])
    acc["true_statements_kept_by_rules"] = [None, f"{int(v[v.passed].human_correct.sum())} of {len(unique_true)}", None]
    acc.to_csv(P / "extractor_accuracy.csv", index=False)
    print(acc.to_string(index=False))
    print(f"\nFinal guidance table: {len(final)} statements")
    print(final[["call", "metric", "target_year", "low", "high"]].to_string(index=False))


if __name__ == "__main__":
    main()
