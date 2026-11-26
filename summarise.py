#!/usr/bin/env python3
"""
Biotech Research Digest Agent - Stage 2: the brain.
Reads digest_data.json (from fetch.py), sends each paper's title + abstract
to an AI model, and gets back a simple, student-friendly summary in the
digest format. Writes digest_with_summaries.json.

The AI connection is provider-agnostic (any OpenAI-compatible API) and is
configured ONLY through environment variables - keys never live in code:
  DIGEST_AI_BASE_URL   e.g. https://api.groq.com/openai/v1
  DIGEST_AI_API_KEY    the secret key (set as a GitHub Actions secret)
  DIGEST_AI_MODEL      e.g. openai/gpt-oss-120b

Run:  python3 summarise.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent

# Groq sits behind Cloudflare, which refuses requests that arrive with
# Python's default user agent (HTTP 403, error 1010) - above all from
# datacenter IPs like GitHub Actions runners. A normal browser user agent
# fixes it. Learned the hard way: the first live workflow run on
# 2026-11-26 fetched 31 papers and got 403 on every single summary call.
AI_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Rohan's rule (2026-11-26): a published digest must NEVER show black boxes.
# AI models sometimes emit characters the PDF font (Helvetica, WinAnsi)
# cannot draw - above all U+2011, the non-breaking hyphen, which reportlab
# prints as a solid black block. Every summary is cleaned the moment it
# arrives, so every output built from it (PDF, post, markdown) is safe.
_CHAR_FIXES = {
    "‑": "-",   # non-breaking hyphen -> normal hyphen
    "‐": "-",   # hyphen
    "­": "",    # soft hyphen -> drop
    "−": "-",   # minus sign
    " ": " ",   # thin space
    " ": " ",   # non-breaking space
}
_GREEK_WORDS = {"α": "alpha", "β": "beta", "γ": "gamma",
                "δ": "delta", "κ": "kappa", "λ": "lambda"}


def _drawable(ch: str) -> bool:
    try:
        ch.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def clean_text(text: str) -> str:
    """Replace or drop every character the digest PDF cannot draw."""
    for bad, good in _CHAR_FIXES.items():
        text = text.replace(bad, good)
    out = []
    for ch in text:
        if _drawable(ch):
            out.append(ch)
        elif ch in _GREEK_WORDS:
            out.append(_GREEK_WORDS[ch])
        # anything else undrawable is dropped - never a black box
    return "".join(out)

PROMPT = """You simplify new biotech research for BSc Biotechnology students in India.

Rules:
- Use only facts from the abstract given. Never invent results, numbers or claims.
- Plain, simple English. Explain any hard word in brackets the first time you use it.
- Sound like a smart senior explaining to a junior, not like a textbook.
- Write the way a person talks, not the way AI writes. Short, simple sentences.
- Keep punctuation minimal and natural. No semicolons. No slashes between words. No long chains of commas. If a sentence needs lots of punctuation, split it into two sentences. Add a mark only when it genuinely helps the reader.
- Use brackets only to explain a hard word, nothing else.
- The headline must be understood instantly by a student who has never seen this topic. Avoid protein names, gene names and abbreviations in the headline. Say what happened in everyday words.
- Output ONLY a JSON object with these keys:
  "headline": one short, clear line saying what the paper found (max 12 words)
  "what": what the researchers did and found, 2-3 simple sentences
  "why": why it matters for science, medicine or daily life, 1-2 simple sentences

Paper title: {title}
Journal: {journal}
Abstract: {abstract}
"""


def summarise_one(paper: dict, base_url: str, api_key: str, model: str) -> dict:
    body = json.dumps({
        "model": model,
        "messages": [{
            "role": "user",
            "content": PROMPT.format(
                title=paper["title"],
                journal=paper.get("journal", ""),
                abstract=paper.get("abstract", "")[:4000],
            ),
        }],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": AI_USER_AGENT,
        },
    )
    # Groq's free tier also caps how much we can ask per minute. Fire all
    # 31 papers at once and most calls bounce with HTTP 429 - run #2 on
    # 2026-11-26 summarised only 8 of 31 that way. So: on a 429 (or a
    # transient 5xx), wait and retry the same paper instead of dropping it.
    data = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or attempt == 4:
                raise
            wait = int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1)
            print(f"    rate limited (HTTP {e.code}) - waiting {wait}s, retrying")
            time.sleep(wait)
    summary = json.loads(data["choices"][0]["message"]["content"])
    return {k: clean_text(v) if isinstance(v, str) else v
            for k, v in summary.items()}


def main() -> None:
    base_url = os.environ.get("DIGEST_AI_BASE_URL", "")
    api_key = os.environ.get("DIGEST_AI_API_KEY", "")
    model = os.environ.get("DIGEST_AI_MODEL", "")
    if not (base_url and api_key and model):
        print("AI connection not configured yet.")
        print("Set DIGEST_AI_BASE_URL, DIGEST_AI_API_KEY and DIGEST_AI_MODEL first.")
        sys.exit(1)

    papers = json.loads((HERE / "digest_data.json").read_text())
    out = []
    for p in papers:
        if not p.get("abstract"):
            continue  # nothing to simplify honestly - skip
        try:
            s = summarise_one(p, base_url, api_key, model)
            if not (s.get("headline") or "").strip():
                # The model occasionally returns an empty headline. Fall
                # back to the paper's own title rather than post a blank.
                s["headline"] = clean_text(p["title"])[:80]
            out.append({**p, "summary": s})
            print(f"  summarised: {s.get('headline', p['title'])[:70]}")
            time.sleep(3)  # pace the calls - stay under the per-minute cap
        except Exception as e:
            print(f"  ! failed for PMID {p.get('pmid')}: {e}")
    (HERE / "digest_with_summaries.json").write_text(json.dumps(out, indent=2))
    print(f"\nDone: {len(out)} summaries -> digest_with_summaries.json")
    if not out:
        # Never let a run sail on green and post an empty digest. If every
        # summary call failed (or no papers arrived), turn the run red so
        # the failure is impossible to miss.
        print("ERROR: 0 summaries produced - refusing to build an empty digest.")
        sys.exit(1)


if __name__ == "__main__":
    main()
