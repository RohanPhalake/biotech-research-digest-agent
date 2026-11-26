#!/usr/bin/env python3
"""
Biotech Research Digest Agent - Stage 1: PubMed fetcher.
Fetches the most recent papers for each topic in topics.json from PubMed
(free NCBI E-utilities API, no key needed), removes duplicates across
topics, and writes digest_data.json + a readable sample_digest.md.

Run:  python3 fetch.py [days_back] [per_topic]
Defaults: last 7 days, up to 3 papers per topic.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HERE = Path(__file__).parent
HEADERS = {"User-Agent": "BiotechResearchDigestAgent/0.1 (student project)"}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


# Quality filter: PubMed also returns items that are not new research.
# Correction and retraction notices, editorials and comments would waste
# the brain's time and confuse readers, so they never enter the digest.
# Papers without a real abstract are dropped too - there is nothing to
# summarise honestly.
_DROP_TITLE_PREFIXES = (
    "correction", "erratum", "retraction", "comment on",
    "editorial", "author correction", "publisher correction",
)


def keep_paper(p: dict) -> bool:
    title = p.get("title", "").strip().lower()
    if any(title.startswith(prefix) for prefix in _DROP_TITLE_PREFIXES):
        return False
    return len(p.get("abstract", "").strip()) >= 200


def esearch(query: str, days: int, retmax: int) -> list[str]:
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": retmax,
        "sort": "pub_date",
        "datetype": "pdat",
        "reldate": days,
        "retmode": "json",
    }
    data = json.loads(get(f"{BASE}/esearch.fcgi?{urllib.parse.urlencode(params)}"))
    return data["esearchresult"]["idlist"]


def efetch(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    params = {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"}
    root = ET.fromstring(get(f"{BASE}/efetch.fcgi?{urllib.parse.urlencode(params)}"))
    papers = []
    for art in root.iter("PubmedArticle"):
        pmid_el = art.find(".//PMID")
        title_el = art.find(".//ArticleTitle")
        journal_el = art.find(".//Journal/Title")
        year_el = art.find(".//PubDate/Year")
        month_el = art.find(".//PubDate/Month")
        abstract = " ".join(
            (a.text or "") for a in art.findall(".//AbstractText")
        ).strip()
        pmid = pmid_el.text if pmid_el is not None else ""
        papers.append({
            "pmid": pmid,
            "title": "".join(title_el.itertext()).strip() if title_el is not None else "",
            "journal": journal_el.text if journal_el is not None else "",
            "date": " ".join(x for x in [
                month_el.text if month_el is not None else "",
                year_el.text if year_el is not None else "",
            ] if x),
            "abstract": abstract,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        })
    return papers


def main() -> None:
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    per_topic = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    topics = json.loads((HERE / "topics.json").read_text())

    seen: dict[str, dict] = {}
    for topic in topics:
        try:
            ids = esearch(topic["query"], days, per_topic)
        except Exception as e:
            print(f"  ! search failed for {topic['name']}: {e}")
            continue
        time.sleep(0.4)  # be polite to the free API
        try:
            papers = efetch(ids)
        except Exception as e:
            print(f"  ! fetch failed for {topic['name']}: {e}")
            continue
        time.sleep(0.4)
        for p in papers:
            if p["pmid"] and p["pmid"] not in seen:
                p["topic"] = topic["name"]
                seen[p["pmid"]] = p
        print(f"  {topic['name']}: {len(papers)} papers")

    fetched = list(seen.values())
    papers = [p for p in fetched if keep_paper(p)]
    dropped = len(fetched) - len(papers)
    if dropped:
        print(f"  quality filter dropped {dropped} item(s)")
    (HERE / "digest_data.json").write_text(json.dumps(papers, indent=2))

    lines = [f"# Sample fetch - {len(papers)} unique papers, last {days} days\n"]
    by_topic: dict[str, list[dict]] = {}
    for p in papers:
        by_topic.setdefault(p["topic"], []).append(p)
    for topic, plist in by_topic.items():
        lines.append(f"\n## {topic}")
        for p in plist:
            snippet = (p["abstract"][:220] + "...") if len(p["abstract"]) > 220 else p["abstract"]
            lines.append(f"\n- **{p['title']}**")
            lines.append(f"  {p['journal']} - {p['date']} - {p['url']}")
            if snippet:
                lines.append(f"  {snippet}")
    (HERE / "sample_digest.md").write_text("\n".join(lines))
    print(f"\nDone: {len(papers)} unique papers -> digest_data.json, sample_digest.md")


if __name__ == "__main__":
    main()
