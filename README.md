# Biotech Research Digest Agent

A daily research digest for biotechnology students, built by a biotechnology student.

## What it does

Every morning, the agent:

1. Fetches the newest papers from PubMed
2. Summarises each one in simple, student friendly language
3. Tags it with the syllabus subject and unit it connects to (Cell Biology, Biochemistry, Molecular Biology)
4. Posts one clean digest to a Telegram channel

## Who it is for

BSc Biotechnology students and teachers. Anyone can join the channel with one tap, no accounts, no logins: https://t.me/biotechresearchdigest New discoveries and important research updates lead the digest. A syllabus only view is there whenever a student wants just the syllabus relevant papers.

## How it works

PubMed → Python program → AI summarisation → quality check → Telegram

The video below shows how the Biotech Research Digest Agent works.
https://github.com/user-attachments/assets/493cc950-3360-4021-940d-092d8128457f

## Status

Live. A new digest is posted to the Telegram channel every morning by around 8:00 AM IST. The pipeline runs on GitHub Actions and includes a duplicate protection lock, so only one digest can ever go out per day.

## Roadmap

- [x] Project setup (GitHub home + README)
- [x] Python program: PubMed fetch + AI summaries
- [x] Telegram channel delivery
- [x] Syllabus tagging
- [ ] WhatsApp delivery (exploring)

## About

Built by Rohan Phalake, SY BSc Biotechnology student at Pillai College of Arts, Commerce & Science, New Panvel.
