"""Made-up test resume (no real person) as DOCX and text PDF, for smoke tests."""

import os
import sys

import docx
import pymupdf

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "test_resumes")

LINES = [
    ("TEST RESUME - MADE UP PERSON FOR DEMO", True),
    ("Name: Asha Testperson (made-up)", False),
    ("Email: asha.test@example.com | Phone: +91 90000 00000", False),
    ("Headline: Junior Python Backend Developer", False),
    ("", False),
    ("Summary", True),
    ("Python developer with 2 years of experience building REST APIs with FastAPI and Postgres.", False),
    ("", False),
    ("Skills", True),
    ("Python, FastAPI, SQL, Postgres, Docker, Git, basic RAG, Google Gemini API, pandas", False),
    ("", False),
    ("Experience", True),
    ("Backend Developer, ExampleSoft (2024 - 2026): built REST APIs with FastAPI, wrote SQL queries,", False),
    ("containerised services with Docker, added a document Q&A feature using embeddings and Postgres.", False),
    ("Intern, Sample Labs (2023): wrote Python scripts for data cleaning with pandas.", False),
    ("", False),
    ("Education", True),
    ("B.Tech in Computer Science, Test Institute of Technology, 2023", False),
    ("", False),
    ("Projects", True),
    ("Helpdesk chatbot with FastAPI and Gemini API; recipe search app with Postgres full-text search.", False),
]


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    # DOCX
    d = docx.Document()
    for text, bold in LINES:
        p = d.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
    d.save(os.path.join(OUT, "test_resume.docx"))

    # Text PDF
    pdf = pymupdf.open()
    page = pdf.new_page()
    y = 50
    for text, bold in LINES:
        page.insert_text((50, y), text, fontsize=10, fontname="helv")
        y += 14
        if y > 780:
            page = pdf.new_page()
            y = 50
    pdf.save(os.path.join(OUT, "test_resume.pdf"))

    # Scanned-style PDF: an image-only page with no text layer.
    scan = pymupdf.open()
    scan.new_page()
    scan.save(os.path.join(OUT, "scanned_no_text.pdf"))
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
