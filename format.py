#!/usr/bin/env python3
"""
Biotech Research Digest Agent - Stage 3: formatting.
Reads digest_with_summaries.json (from summarise.py) and builds the daily
digest in the locked format Rohan approved on 2026-11-26:
  - digest.md            readable digest, generous spacing, link after summary
  - telegram_posts.json  one channel post per paper, ready to send
  - digest.pdf           the same digest as a clean PDF

Per item, always in this order: topic label, headline, what they did,
Why it matters, journal name, then the "Read the paper" link AFTER the
summary. Never crammed.

Run:  python3 format.py
"""
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent


def esc_html(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def label_for(p: dict) -> str:
    link = p.get("syllabus_link", "").strip()
    if link:
        return f"{p['topic'].upper()}  ·  SYLLABUS LINK: {link.upper()}"
    return f"{p['topic'].upper()}  ·  DISCOVERY"


def build_markdown(papers: list[dict], today: str) -> str:
    lines = [
        "# Biotech Research Digest",
        f"**{today}**  ·  {len(papers)} new papers, explained simply",
        "",
    ]
    for p in papers:
        s = p["summary"]
        lines += [
            f"**{label_for(p)}**",
            "",
            f"### {s['headline']}",
            "",
            s["what"],
            "",
            f"**Why it matters:**  {s['why']}",
            "",
            f"*{p.get('journal', '')}*",
            "",
            f"Read the paper: {p['url']}",
            "",
            "---",
            "",
        ]
    lines.append("*Biotech Research Digest Agent - a project by Rohan Phalake, "
                 "SY BSc Biotechnology, Pillai College, New Panvel.*")
    return "\n".join(lines)


def build_telegram_posts(papers: list[dict], today: str) -> list[str]:
    header = (
        f"<b>Biotech Research Digest</b>\n{today}\n"
        f"{len(papers)} new papers, explained in simple words."
    )
    posts = [header]
    for p in papers:
        s = p["summary"]
        posts.append(
            f"<b>{esc_html(label_for(p))}</b>\n\n"
            f"<b>{esc_html(s['headline'])}</b>\n\n"
            f"{esc_html(s['what'])}\n\n"
            f"<b>Why it matters:</b>  {esc_html(s['why'])}\n\n"
            f"<i>{esc_html(p.get('journal', ''))}</i>\n"
            f'Read the paper: <a href="{p["url"]}">{p["url"]}</a>'
        )
    return posts


def build_pdf(papers: list[dict], today: str) -> None:
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (HRFlowable, Paragraph, SimpleDocTemplate,
                                    Spacer)

    accent = HexColor("#0E7C61")
    dark = HexColor("#1A2332")
    body = HexColor("#2E3440")
    muted = HexColor("#7A8194")
    rule = HexColor("#D8DCE3")

    styles = {
        "kicker": ParagraphStyle("kicker", fontName="Helvetica-Bold",
                                 fontSize=8.5, leading=11, textColor=accent,
                                 spaceAfter=4),
        "title": ParagraphStyle("title", fontName="Helvetica-Bold",
                                fontSize=24, leading=29, textColor=dark,
                                spaceAfter=4),
        "subtitle": ParagraphStyle("subtitle", fontName="Helvetica",
                                   fontSize=10.5, leading=14, textColor=muted,
                                   spaceAfter=2),
        "topic": ParagraphStyle("topic", fontName="Helvetica-Bold",
                                fontSize=8, leading=10, textColor=accent,
                                spaceBefore=22, spaceAfter=4),
        "headline": ParagraphStyle("headline", fontName="Helvetica-Bold",
                                   fontSize=13, leading=17.5, textColor=dark,
                                   spaceAfter=7),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10.5,
                               leading=16.5, textColor=body, spaceAfter=6),
        "source": ParagraphStyle("source", fontName="Helvetica", fontSize=8.5,
                                 leading=11, textColor=muted, spaceAfter=2),
        "link": ParagraphStyle("link", fontName="Helvetica", fontSize=9.5,
                               leading=13, textColor=accent, spaceBefore=4,
                               spaceAfter=2),
        "footer": ParagraphStyle("footer", fontName="Helvetica-Oblique",
                                 fontSize=8.5, leading=11, textColor=muted,
                                 spaceBefore=16),
    }

    def esc(text: str) -> str:
        # Second guard against characters the PDF font cannot draw.
        text = (text or "").replace("‑", "-").replace("‐", "-")
        return esc_html(text)

    doc = SimpleDocTemplate(
        str(HERE / "digest.pdf"), pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=18 * mm, bottomMargin=16 * mm,
        title="Biotech Research Digest", author="Biotech Research Digest Agent",
    )
    story = [
        Paragraph("BIOTECH RESEARCH DIGEST", styles["kicker"]),
        Paragraph("Today's Digest", styles["title"]),
        Paragraph(f"{today}  ·  {len(papers)} new papers, explained simply",
                  styles["subtitle"]),
        Spacer(1, 6),
        HRFlowable(width="100%", thickness=0.7, color=rule),
    ]
    for i, p in enumerate(papers):
        s = p["summary"]
        story.append(Paragraph(esc(label_for(p)), styles["topic"]))
        story.append(Paragraph(esc(s.get("headline", "")), styles["headline"]))
        story.append(Paragraph(esc(s.get("what", "")), styles["body"]))
        story.append(Paragraph(f"<b>Why it matters:</b>  {esc(s.get('why', ''))}",
                               styles["body"]))
        story.append(Paragraph(esc(p.get("journal", "")), styles["source"]))
        story.append(Paragraph(
            f'Read the paper:  <link href="{p["url"]}" color="#0E7C61">'
            f'<u>{p["url"]}</u></link>', styles["link"]))
        if i < len(papers) - 1:
            story.append(Spacer(1, 12))
            story.append(HRFlowable(width="100%", thickness=0.5, color=rule))
    story.append(Paragraph(
        "Biotech Research Digest Agent - a project by Rohan Phalake, "
        "SY BSc Biotechnology, Pillai College, New Panvel.", styles["footer"]))
    doc.build(story)


def main() -> None:
    papers = json.loads((HERE / "digest_with_summaries.json").read_text())
    today = date.today().strftime("%A, %d %B %Y")
    (HERE / "digest.md").write_text(build_markdown(papers, today))
    posts = build_telegram_posts(papers, today)
    (HERE / "telegram_posts.json").write_text(json.dumps(posts, indent=2))
    build_pdf(papers, today)
    print(f"Built digest.md, telegram_posts.json ({len(posts)} posts), digest.pdf "
          f"for {len(papers)} papers")


if __name__ == "__main__":
    main()
