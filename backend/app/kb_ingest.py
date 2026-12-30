"""One-time KB ingest: Google Doc (docx) -> markdown -> heading chunks -> embeddings -> pgvector.

Run:
  python -m app.kb_ingest data/kb.docx            # dry run: show chunks
  python -m app.kb_ingest data/kb.docx --embed    # embed and store (replaces old chunks)
"""

import argparse
import re
import sys
import time
import zipfile
import xml.etree.ElementTree as ET

from . import config, db, llm

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _para_text(p_el) -> str:
    parts = []
    for node in p_el.iter():
        if node.tag == f"{{{NS['w']}}}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{{{NS['w']}}}tab":
            parts.append(" ")
        elif node.tag == f"{{{NS['w']}}}br":
            parts.append("\n")
    return "".join(parts)


def _para_style(p_el) -> str:
    ppr = p_el.find("w:pPr", NS)
    if ppr is not None:
        ps = ppr.find("w:pStyle", NS)
        if ps is not None:
            return ps.get(f"{{{NS['w']}}}val") or ""
        if ppr.find("w:numPr", NS) is not None:
            return "ListParagraph"
    return ""


def _table_md(tbl_el) -> str:
    rows = []
    for tr in tbl_el.findall("w:tr", NS):
        cells = []
        for tc in tr.findall("w:tc", NS):
            texts = [_clean(_para_text(p)) for p in tc.findall("w:p", NS)]
            cells.append(" ".join(t for t in texts if t).replace("|", "/"))
        rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def docx_to_markdown(path: str) -> str:
    """Read the docx body in order. Heading styles become #, ##, ###. Tables stay as markdown tables."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find("w:body", NS)
    out = []
    for el in list(body):
        tag = el.tag.split("}")[-1]
        if tag == "p":
            text = _clean(_para_text(el)).strip()
            if not text:
                continue
            style = _para_style(el)
            m = re.match(r"(?i)heading\s*(\d)", style)
            if m:
                out.append("#" * min(6, int(m.group(1))) + " " + text)
            elif style.lower().startswith("list") or "bullet" in style.lower():
                out.append("- " + text)
            else:
                out.append(text)
        elif tag == "tbl":
            md = _table_md(el)
            if md:
                out.append(md)
    return "\n\n".join(out)


def parse_sections(md: str) -> list[dict]:
    """One section per lowest-level heading. Keeps the heading path."""
    stack: list[tuple[int, str]] = []
    sections: list[dict] = []
    current = None
    for line in md.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            title = _clean(m.group(2))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            current = {"path": [t for _, t in stack], "body": []}
            sections.append(current)
        elif current is not None:
            current["body"].append(line)
    for s in sections:
        s["body"] = "\n".join(s["body"]).strip()
    return [s for s in sections if s["body"]]


def _size(text: str) -> int:
    return len(_clean(text))


def merge_small_sections(sections: list[dict]) -> list[dict]:
    """Sections under CHUNK_MIN_CHARS merge with the next sibling and keep both names."""
    out: list[dict] = []
    i = 0
    while i < len(sections):
        cur = {"path": list(sections[i]["path"]), "body": sections[i]["body"]}
        while (
            _size(cur["body"]) < config.CHUNK_MIN_CHARS
            and i + 1 < len(sections)
            and sections[i + 1]["path"][:-1] == cur["path"][:-1]
        ):
            nxt = sections[i + 1]
            cur["path"][-1] = f"{cur['path'][-1]} + {nxt['path'][-1]}"
            cur["body"] = cur["body"] + "\n\n" + nxt["body"]
            i += 1
        out.append(cur)
        i += 1
    return out


def _overlap_tail(text: str, n: int) -> str:
    if len(text) <= n:
        return ""
    tail = text[-n:]
    m = re.search(r"\s", tail)
    return tail[m.start() + 1:].strip() if m else tail.strip()


def split_body(body: str) -> list[str]:
    """Split at paragraph boundaries when the section is long. 50-token overlap. Tables stay whole."""
    if len(body) <= config.CHUNK_TARGET_CHARS:
        return [body]
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for b in blocks:
        extra = len(b) + (2 if cur else 0)
        if cur and cur_len + extra > config.CHUNK_TARGET_CHARS:
            text = "\n\n".join(cur)
            chunks.append(text)
            tail = _overlap_tail(text, config.CHUNK_OVERLAP_CHARS)
            if len(b) + len(tail) + 2 > config.CHUNK_TARGET_CHARS:
                # A single large block (for example a table): keep it whole on its own.
                chunks.append(b)
                cur, cur_len = [], 0
            else:
                cur = [tail, b] if tail else [b]
                cur_len = len("\n\n".join(cur))
        else:
            cur.append(b)
            cur_len += extra
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


def make_chunks(md: str) -> list[dict]:
    sections = merge_small_sections(parse_sections(md))
    chunks = []
    for sec in sections:
        section = " > ".join(sec["path"])
        for part in split_body(sec["body"]):
            chunks.append({"section": section, "content": part, "embed_text": f"{section}\n\n{part}"})
    return chunks


def embed_and_store(chunks: list[dict]) -> int:
    db.init_db()
    with db.connect() as conn:
        conn.execute("TRUNCATE kb_chunks RESTART IDENTITY")
    for n, ch in enumerate(chunks, 1):
        vec = llm.embed("kb_ingest", ch["embed_text"])
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO kb_chunks (section, content, embedding) VALUES (%s, %s, %s::vector)",
                (ch["section"], ch["content"], "[" + ",".join(f"{x:.6f}" for x in vec) + "]"),
            )
        print(f"  [{n}/{len(chunks)}] {ch['section']} ({len(ch['content'])} chars)", flush=True)
        if n < len(chunks):
            time.sleep(2.2)  # stay under 30 requests per minute
    return len(chunks)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--embed", action="store_true", help="embed and store in pgvector")
    ap.add_argument("--dry-run", action="store_true", help="print chunk plan only")
    args = ap.parse_args()

    md = docx_to_markdown(args.docx)
    chunks = make_chunks(md)
    print(f"{len(chunks)} chunks from {args.docx}")
    for n, ch in enumerate(chunks, 1):
        print(f"\n--- chunk {n} | {ch['section']} | {len(ch['content'])} chars")
        print(ch["content"][:400].replace("\n", " ")[:400])
    if args.embed and not args.dry_run:
        count = embed_and_store(chunks)
        print(f"\nStored {count} chunks in kb_chunks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
