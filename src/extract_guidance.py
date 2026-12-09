"""Extract TI's forward-looking capital guidance from call transcripts with a local LLM (version 2).

Runs on a Mac with Ollama (free, local). Uses only the Python standard library.

    python3 src/extract_guidance.py

Input : data/raw/ti_docs/text/*.txt  (plain text of each transcript, kept local)
Output: data/processed/guidance_raw.jsonl  (one line per statement the model found)

Version 2 changes (version 1 results are kept in data/processed/extractor_accuracy_v1.csv):
- Only what TI management says goes to the model. Analyst questions are cut out, because in
  version 1 the model sometimes took an analyst's paraphrase for guidance.
- The prompt states the call date, so "this year" and "next year" can be turned into a year.

The model is asked for exact quotes. Nothing it returns is trusted until
src/validate_guidance.py confirms the quote and the numbers are in the source text.
"""
import json
import pathlib
import re
import sys
import time
import urllib.request

MODEL = "qwen2.5:7b"
OLLAMA_URL = "http://localhost:11434/api/generate"
ROOT = pathlib.Path(__file__).resolve().parents[1]
TEXT_DIR = ROOT / "data/raw/ti_docs/text"
OUT = ROOT / "data/processed/guidance_raw.jsonl"

# Call dates: earnings calls happen the month after the quarter closes.
CALL_DATE = {
    "cmc_2023-02": "2023-02-02", "cmc_2024-02": "2024-02-01", "cmc_2025-02": "2025-02-27", "cmc_2026": "2026-02-24",
    "call_2023Q4": "2024-01-23", "call_2024Q4": "2025-01-23", "call_2025Q1": "2025-04-23",
    "call_2025Q2": "2025-07-22", "call_2025Q3": "2025-10-21", "call_2025Q4": "2026-01-27",
    "call_2026Q1": "2026-04-21", "call_2026Q2": "2026-07-21", "call_2026Q3": "2026-10-21",
}

KEYWORDS = re.compile(r"capex|capital expenditure|capital spending|depreciation|free cash flow", re.I)
CHUNK_CHARS = 2500
OVERLAP = 300
# A speaker line looks like "Name - Company - Title" or, in older transcripts, "Name Company - Title".
# Some PDF pages drop the spaces ("TimothyArcuri-UBSAG-Analyst").
SPEAKER = re.compile(r"^\s*[A-Z][^\n]{2,160}?-[^\n]{2,120}$")

PROMPT = """You read an excerpt from a Texas Instruments call held on {date}. Only TI management is speaking.
In this excerpt "this year" means {year} and "next year" means {next_year}.
Find every forward-looking statement in which management gives a number or range for:
- capex (capital expenditures) for a future year
- depreciation for a future year
- free cash flow per share for a future year

Return JSON: {{"items": [{{"metric": "capex" | "depreciation" | "fcf_per_share",
  "period": "<the single year the number is for, e.g. {year}>",
  "low": <number>, "high": <number>,
  "unit": "USD billions" | "USD per share",
  "quote": "<the exact sentence from the excerpt, copied word for word>"}}]}}
Rules: copy the quote exactly as written. Use low = high for a single number.
Skip results already reported for past periods, percentages of revenue and multi-year averages.
If there is nothing, return {{"items": []}}.

Excerpt:
\"\"\"{chunk}\"\"\"
"""


def doc_key(stem):
    return stem.replace("_transcript", "")


def speaker_turns(text):
    """Split a transcript into (role, start, end) turns. role is management, analyst or other."""
    turns, role, start, pos = [], "other", 0, 0
    for line in text.splitlines(keepends=True):
        s = line.strip()
        m = SPEAKER.match(s) if len(s) < 220 and not s.endswith((".", "?", ",")) else None
        new = None
        if m:
            squashed = s.replace(" ", "").lower()
            title = squashed.rsplit("-", 1)[-1]
            if "analyst" in title:
                new = "analyst"
            elif "texasinstruments" in squashed.rsplit("-", 1)[0]:
                new = "management"
        elif s.lower() == "operator":
            new = "other"
        if new is not None:
            turns.append((role, start, pos))
            role, start = new, pos + len(line)
        pos += len(line)
    turns.append((role, start, pos))
    return [t for t in turns if t[2] > t[1]]


def management_chunks(text):
    for role, a, b in speaker_turns(text):
        if role != "management":
            continue
        step = CHUNK_CHARS - OVERLAP
        for s in range(a, b, step):
            chunk = text[s:min(s + CHUNK_CHARS, b)]
            if KEYWORDS.search(chunk):
                yield s, chunk


def ask(chunk, date):
    year = int(date[:4])
    body = json.dumps({
        "model": MODEL,
        "prompt": PROMPT.format(chunk=chunk, date=date, year=year, next_year=year + 1),
        "format": "json",
        "stream": False,
        "options": {"temperature": 0, "seed": 7},
    }).encode()
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        reply = json.loads(r.read())["response"]
    try:
        return json.loads(reply).get("items", [])
    except (json.JSONDecodeError, AttributeError):
        return [{"parse_error": reply[:500]}]


def main():
    files = sorted(TEXT_DIR.glob("*.txt"))
    if not files:
        sys.exit(f"No transcript text found in {TEXT_DIR}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n_chunks = n_items = 0
    with OUT.open("w") as out:
        for f in files:
            date = CALL_DATE[doc_key(f.stem)]
            relevant = list(management_chunks(f.read_text()))
            print(f"{f.stem}: {len(relevant)} relevant management chunks", flush=True)
            for start, c in relevant:
                n_chunks += 1
                for item in ask(c, date):
                    item.update({"doc": f.stem, "chunk_start": start, "model": MODEL})
                    out.write(json.dumps(item) + "\n")
                    n_items += 1
    print(f"Done: {n_items} statements from {n_chunks} chunks in {(time.time() - t0) / 60:.1f} min -> {OUT}")


if __name__ == "__main__":
    main()
