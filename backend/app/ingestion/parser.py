import re
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
import pdfplumber

SECTION_PATTERN = re.compile(
    r"(?im)^(?:section|sec\.?|article|chapter|rule|schedule)\s+[0-9A-Za-z\(\)\-]+[^\n]{0,100}"
)


@dataclass
class ParsedChunk:
    chunk_index: int
    text: str
    page: int
    section: str
    doc_id: str
    title: str
    filename: str
    act: str
    tax_year: str


def _format_table_markdown(table: list[list[str | None]]) -> str:
    cleaned_rows = [
        [(" ".join((cell or "").split())) for cell in row]
        for row in table
        if any(cell and cell.strip() for cell in row)
    ]
    if not cleaned_rows:
        return ""
    col_count = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_count - len(r)) for r in cleaned_rows]
    header = "| " + " | ".join(padded[0]) + " |"
    separator = "| " + " | ".join(["---"] * col_count) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, separator, *body])


def extract_pdf_pages(file_path: Path) -> list[dict]:
    """Extract per-page text and tables from a PDF while preserving 1-based page numbers."""
    pages: list[dict] = []
    doc = fitz.open(str(file_path))
    try:
        with pdfplumber.open(str(file_path)) as plumber_pdf:
            for page_idx in range(len(doc)):
                fitz_page = doc[page_idx]
                raw_text = fitz_page.get_text("text").strip()

                tables_md: list[str] = []
                if page_idx < len(plumber_pdf.pages):
                    try:
                        extracted_tables = plumber_pdf.pages[page_idx].extract_tables() or []
                        for tbl in extracted_tables:
                            md = _format_table_markdown(tbl)
                            if md:
                                tables_md.append(md)
                    except Exception:
                        pass

                combined = raw_text
                if tables_md:
                    combined = f"{raw_text}\n\n[Extracted Tables]\n" + "\n\n".join(tables_md)

                pages.append({
                    "page": page_idx + 1,
                    "text": combined.strip(),
                })
    finally:
        doc.close()

    return pages


def _detect_section(text: str, current_section: str) -> str:
    match = SECTION_PATTERN.search(text)
    if match:
        return " ".join(match.group(0).split())[:120]
    return current_section


def chunk_pages(
    pages: list[dict],
    doc_id: str,
    title: str,
    filename: str,
    act: str,
    tax_year: str,
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[ParsedChunk]:
    """Split extracted pages into section-aware overlapping chunks."""
    chunks: list[ParsedChunk] = []
    current_section = "General Provisions"
    chunk_counter = 0

    for page_info in pages:
        page_num = page_info["page"]
        text = page_info["text"]
        if not text:
            continue

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        buffer = ""

        for para in paragraphs:
            current_section = _detect_section(para, current_section)

            if len(buffer) + len(para) + 2 <= max_chars:
                buffer = f"{buffer}\n\n{para}".strip() if buffer else para
            else:
                if buffer:
                    chunks.append(
                        ParsedChunk(
                            chunk_index=chunk_counter,
                            text=f"[{title} | {tax_year} | {current_section} | Page {page_num}]\n{buffer}",
                            page=page_num,
                            section=current_section,
                            doc_id=doc_id,
                            title=title,
                            filename=filename,
                            act=act,
                            tax_year=tax_year,
                        )
                    )
                    chunk_counter += 1
                    tail = buffer[-overlap_chars:] if len(buffer) > overlap_chars else buffer
                    buffer = f"{tail}\n\n{para}".strip()
                else:
                    # Single paragraph exceeds max_chars; split cleanly by words
                    start = 0
                    while start < len(para):
                        end = min(start + max_chars, len(para))
                        slice_text = para[start:end].strip()
                        if slice_text:
                            chunks.append(
                                ParsedChunk(
                                    chunk_index=chunk_counter,
                                    text=f"[{title} | {tax_year} | {current_section} | Page {page_num}]\n{slice_text}",
                                    page=page_num,
                                    section=current_section,
                                    doc_id=doc_id,
                                    title=title,
                                    filename=filename,
                                    act=act,
                                    tax_year=tax_year,
                                )
                            )
                            chunk_counter += 1
                        if end >= len(para):
                            break
                        start = max(0, end - overlap_chars)
                    buffer = ""

        if buffer:
            chunks.append(
                ParsedChunk(
                    chunk_index=chunk_counter,
                    text=f"[{title} | {tax_year} | {current_section} | Page {page_num}]\n{buffer}",
                    page=page_num,
                    section=current_section,
                    doc_id=doc_id,
                    title=title,
                    filename=filename,
                    act=act,
                    tax_year=tax_year,
                )
            )
            chunk_counter += 1

    return chunks
