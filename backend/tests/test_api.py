import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import init_db
from app.ingestion.parser import chunk_pages
from app.main import app


def test_section_aware_chunking_preserves_page_and_section():
    pages = [
        {
            "page": 3,
            "text": "Section 80CCD(1B) — Additional NPS Deduction\n\nUp to Rs. 50,000 is deductible over and above Section 80C.",
        }
    ]
    chunks = chunk_pages(
        pages=pages,
        doc_id="doc-1",
        title="Deductions Guide",
        filename="deductions.pdf",
        act="Income-tax Act",
        tax_year="AY 2026-27",
    )
    assert len(chunks) == 1
    assert chunks[0].page == 3
    assert "80CCD(1B)" in chunks[0].section
    assert "Page 3" in chunks[0].text


@pytest.mark.asyncio
async def test_health_and_calculator_endpoints():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        calc = await client.post(
            "/api/calculators/regime-compare",
            json={"tax_year": "AY 2026-27", "gross_salary": 1_800_000, "deduction_80c": 150_000},
        )
        assert calc.status_code == 200
        data = calc.json()
        assert "recommended_regime" in data
        assert data["new_regime"]["total_tax"] > 0

        dataset = await client.get("/api/eval/dataset")
        assert dataset.status_code == 200
        assert len(dataset.json()) >= 10
