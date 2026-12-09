"""Check every statement the local model extracted, using plain rules (no AI).

    python3 src/validate_guidance.py

Input : data/processed/guidance_raw.jsonl     (model output)
        data/raw/ti_docs/text/*.txt            (source transcripts, local only)
Output: data/processed/guidance_validated.csv (every raw row, with pass/fail and the reason)

A row passes only if all of these hold:
  1. quote_in_source   the quote appears word for word in the transcript (ignoring spaces, because
                       some PDF pages lose their spaces when converted to text)
  2. metric_in_context the quote, or the 400 characters of transcript just before it, names the
                       metric (capex, depreciation, free cash flow per share)
  3. numbers_in_quote  low and high both appear in the quote (2300 and "2.3 billion" count as the same)
  4. year_in_context   the target year is a single year written in the quote or the 400 characters
                       just before it (2026 or '26), or "this year" / "next year" matching the call date
  5. forward_looking   the target year is the call year or later (reported results are not guidance)
  6. said_by_ti        the quote sits inside a turn spoken by TI management, not an analyst
  7. plausible         the value is in a sane range for TI: capex and depreciation $0.5B to $10B,
                       free cash flow per share $1 to $30 (catches revenue figures read as capex)
Duplicates (same call, metric, year, low and high) keep the first row.
"""
import json
import pathlib
import re

import pandas as pd

from extract_guidance import CALL_DATE, speaker_turns

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data/processed/guidance_raw.jsonl"
TEXT = ROOT / "data/raw/ti_docs/text"
OUT = ROOT / "data/processed/guidance_validated.csv"

CONTEXT = 400
PLAUSIBLE = {"capex": (0.5, 10), "depreciation": (0.5, 10), "fcf_per_share": (1, 30)}
METRIC_WORDS = {
    "capex": r"capex|capital expenditure|capital spending",
    "depreciation": r"depreciation",
    "fcf_per_share": r"free cash flow per share|per share of free cash flow|free cash flow.{0,40}per share",
}


def norm(s):
    s = s.replace("\u2019", "'").replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def numbers_in(text):
    """All numbers in the text, with billions also expressed in millions."""
    vals = set()
    for m in re.finditer(r"\$?(\d+(?:\.\d+)?)\s*(billion|million)?", text):
        v = float(m.group(1))
        vals.add(round(v, 3))
        if m.group(2) == "billion":
            vals.add(round(v * 1000, 3))
    return vals


def number_ok(x, vals):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return False
    return round(x, 3) in vals or round(x / 1000, 3) in vals


def plausible(metric, low, high):
    try:
        lo, hi = float(low), float(high)
    except (TypeError, ValueError):
        return False
    if metric in ("capex", "depreciation"):
        lo, hi = [v / 1000 if v > 100 else v for v in (lo, hi)]  # model sometimes answers in millions
    a, b = PLAUSIBLE.get(metric, (0, -1))
    return a <= lo <= hi <= b


def year_ok(period, quote, call_year):
    if not re.fullmatch(r"20\d\d", str(period).strip()):
        return False
    y = str(period).strip()
    if y in quote or f"'{y[2:]}" in quote:
        return True
    if int(y) == call_year and re.search(r"this year|for the year|full year", quote):
        return True
    return int(y) == call_year + 1 and "next year" in quote


def main():
    rows = [json.loads(line) for line in RAW.open()]
    raw_text = {p.stem.replace("_transcript", ""): p.read_text() for p in TEXT.glob("*.txt")}
    sources = {k: norm(v) for k, v in raw_text.items()}
    # Management turns as normalised text, to check who said each quote.
    mgmt = {k: norm(" ".join(v[a:b] for r, a, b in speaker_turns(v) if r == "management")) for k, v in raw_text.items()}
    out = []
    seen = set()
    for r in rows:
        doc = r.get("doc", "").replace("_transcript", "")
        q = norm(str(r.get("quote", "")))
        src = sources.get(doc, "")
        pos = src.find(q) if q else -1
        if pos < 0 and q:  # some PDF pages lose their spaces in text extraction: compare without spaces
            pos = src.replace(" ", "").find(q.replace(" ", ""))
            if pos >= 0:   # map back to an approximate position in the spaced text
                pos = int(pos * len(src) / max(len(src.replace(" ", "")), 1))
        ctx = (src[max(0, pos - CONTEXT):pos] + " " + q) if pos >= 0 else q
        checks = {
            "quote_in_source": pos >= 0,
            "metric_in_context": bool(re.search(METRIC_WORDS.get(r.get("metric"), r"^$"), ctx)),
            "numbers_in_quote": number_ok(r.get("low"), numbers_in(q)) and number_ok(r.get("high"), numbers_in(q)),
            "year_in_context": year_ok(r.get("period"), ctx, int(CALL_DATE.get(doc, "2100")[:4])),
            "forward_looking": str(r.get("period", "")).strip()[:4].isdigit()
            and int(str(r["period"]).strip()[:4]) >= int(CALL_DATE.get(doc, "2100")[:4]),
            "plausible": plausible(r.get("metric"), r.get("low"), r.get("high")),
            "said_by_ti": bool(q) and (q in mgmt.get(doc, "") or q.replace(" ", "") in mgmt.get(doc, "").replace(" ", "")),
        }
        failed = [k for k, v in checks.items() if not v]
        key = (doc, r.get("metric"), str(r.get("period")), str(r.get("low")), str(r.get("high")))
        if not failed and key in seen:
            failed = ["duplicate"]
        if not failed:
            seen.add(key)
        low, high = r.get("low"), r.get("high")
        # Store money in USD billions, whatever unit the model used.
        if r.get("metric") in ("capex", "depreciation") and not failed:
            low, high = [float(v) / 1000 if float(v) > 100 else float(v) for v in (low, high)]
        out.append({"call": doc, "call_date": CALL_DATE.get(doc), "metric": r.get("metric"),
                    "target_year": r.get("period"), "low": low, "high": high,
                    "quote": r.get("quote", r.get("parse_error", "")), "passed": not failed,
                    "failed_checks": ";".join(failed), **checks})
    df = pd.DataFrame(out)
    df.to_csv(OUT, index=False)
    print(f"{len(df)} model statements, {df.passed.sum()} passed every check, {(~df.passed).sum()} rejected")
    print(df.failed_checks.str.split(";").explode().value_counts().drop("", errors="ignore").to_string())


if __name__ == "__main__":
    main()
