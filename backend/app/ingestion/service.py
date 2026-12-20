import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.ingestion.parser import chunk_pages, extract_pdf_pages
from app.ingestion.vector_store import vector_store
from app.models.db import DocumentRecord


async def ingest_pdf_file(
    db: AsyncSession,
    source_path: Path,
    filename: str,
    title: str,
    act: str,
    tax_year: str,
    copy_to_uploads: bool = True,
) -> DocumentRecord:
    """Extract, chunk, index into Qdrant, and record a PDF document in the database."""
    doc_id = str(uuid4())
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    if copy_to_uploads:
        dest_path = upload_dir / f"{doc_id}_{filename}"
        shutil.copy2(source_path, dest_path)
    else:
        dest_path = source_path

    pages = extract_pdf_pages(dest_path)
    chunks = chunk_pages(
        pages=pages,
        doc_id=doc_id,
        title=title,
        filename=filename,
        act=act,
        tax_year=tax_year,
    )
    chunk_count = vector_store.index_chunks(chunks)

    record = DocumentRecord(
        id=doc_id,
        filename=filename,
        title=title,
        act=act,
        tax_year=tax_year,
        total_pages=len(pages),
        chunk_count=chunk_count,
        file_path=str(dest_path),
        status="indexed",
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def seed_sample_documents(db: AsyncSession) -> list[DocumentRecord]:
    """Generate sample Indian tax PDFs if missing and ingest any not yet indexed."""
    from app.ingestion.seed_pdfs import ensure_sample_pdfs

    sample_dir = Path(settings.sample_docs_dir)
    specs = ensure_sample_pdfs(sample_dir)

    existing_rows = (await db.execute(select(DocumentRecord.filename))).scalars().all()
    existing_names = set(existing_rows)

    created: list[DocumentRecord] = []
    for spec in specs:
        if spec["filename"] in existing_names:
            continue
        rec = await ingest_pdf_file(
            db=db,
            source_path=sample_dir / spec["filename"],
            filename=spec["filename"],
            title=spec["title"],
            act=spec["act"],
            tax_year=spec["tax_year"],
            copy_to_uploads=True,
        )
        created.append(rec)
    return created
