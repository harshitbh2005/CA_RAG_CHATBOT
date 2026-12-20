import json
import logging
import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.llm import llm_client
from app.models.db import EvalRun
from app.rag.agent import run_ca_rag

logger = logging.getLogger(__name__)

GOLDEN_DATASET: list[dict[str, Any]] = [
    {
        "id": "tax-01",
        "question": "What is the Section 87A rebate threshold under the New Tax Regime for AY 2026-27?",
        "ground_truth": "Under Finance Act 2025 for AY 2026-27, the Section 87A rebate applies up to Rs. 12,00,000 of normal taxable income (rebate up to Rs. 60,000), making salaried income up to Rs. 12,75,000 effectively tax-free after Rs. 75,000 standard deduction.",
        "expected_keywords": ["12,00,000", "87A", "60,000", "75,000"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-02",
        "question": "What is the maximum deduction allowed under Section 80C and Section 80CCD(1B) in the Old Regime?",
        "ground_truth": "Section 80C allows up to Rs. 1,50,000 combined deduction, and Section 80CCD(1B) provides an additional Rs. 50,000 exclusive deduction for NPS Tier-I contributions under the Old Tax Regime.",
        "expected_keywords": ["1,50,000", "50,000", "80CCD(1B)", "NPS"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-03",
        "question": "Can I claim employer NPS contribution under Section 80CCD(2) in the New Tax Regime?",
        "ground_truth": "Yes, employer contribution to NPS under Section 80CCD(2) is allowed in the New Tax Regime up to 14% of Basic + DA.",
        "expected_keywords": ["80CCD(2)", "14%", "New", "NPS"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-04",
        "question": "How is HRA exemption calculated under Section 10(13A)?",
        "ground_truth": "HRA exemption under Section 10(13A) and Rule 2A is the minimum of: (1) Actual HRA received, (2) Rent paid minus 10% of salary (Basic + DA), and (3) 50% of salary for metro cities or 40% for non-metro cities.",
        "expected_keywords": ["10(13A)", "50%", "40%", "10%"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-05",
        "question": "What is the STCG and LTCG tax rate on listed equity shares after July 2024?",
        "ground_truth": "Listed equity shares held up to 12 months attract 20% STCG u/s 111A, while shares held over 12 months attract 12.5% LTCG u/s 112A above the Rs. 1,25,000 annual exemption.",
        "expected_keywords": ["20%", "12.5%", "111A", "112A", "1,25,000"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-06",
        "question": "What is the Section 80D health insurance deduction limit for self and senior citizen parents?",
        "ground_truth": "Under Section 80D (Old Regime), Rs. 25,000 is allowed for self/family (below 60) plus Rs. 50,000 for senior citizen parents aged 60+, totaling up to Rs. 75,000 (or Rs. 1,00,000 if taxpayer is also a senior citizen).",
        "expected_keywords": ["80D", "25,000", "50,000"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-07",
        "question": "How does presumptive taxation under Section 44ADA work for freelance software consultants?",
        "ground_truth": "Under Section 44ADA, resident specified professionals with gross receipts up to Rs. 50,00,000 (Rs. 75,00,000 if cash receipts <= 5%) can declare 50% of receipts as taxable income without detailed books or audit.",
        "expected_keywords": ["44ADA", "50%", "50,00,000", "75,00,000"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-08",
        "question": "What are the turnover thresholds for mandatory GST registration under Section 22 of CGST Act?",
        "ground_truth": "Under Section 22 of the CGST Act, GST registration is required if aggregate turnover exceeds Rs. 20,00,000 for services (Rs. 10,00,000 in special category states) or Rs. 40,00,000 for exclusive supply of goods.",
        "expected_keywords": ["20,00,000", "40,00,000", "Section 22", "CGST"],
        "expected_act": "CGST Act",
    },
    {
        "id": "tax-09",
        "question": "Which credits are blocked under Section 17(5) of the CGST Act?",
        "ground_truth": "Section 17(5) blocks Input Tax Credit on motor vehicles for personal/passenger transport (<=13 seats), food and beverages, club memberships, health insurance (unless obligatory), and works contracts for immovable property.",
        "expected_keywords": ["17(5)", "motor", "food", "club"],
        "expected_act": "CGST Act",
    },
    {
        "id": "tax-10",
        "question": "How can I save LTCG tax on selling a residential house property under Section 54 and 54EC?",
        "ground_truth": "Section 54 exempts LTCG (up to Rs. 10 Crore) if reinvested in another residential house within 1 year before / 2 years after purchase or 3 years construction; Section 54EC exempts up to Rs. 50L invested in NHAI/REC 5-year bonds within 6 months.",
        "expected_keywords": ["Section 54", "54EC", "50,00,000", "bonds"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-11",
        "question": "What is the surcharge cap under the New Tax Regime for income above Rs. 5 Crore?",
        "ground_truth": "Under the New Tax Regime (Section 115BAC), the highest surcharge rate is capped at 25% even when total income exceeds Rs. 5 Crore, compared to 37% under the Old Regime.",
        "expected_keywords": ["25%", "37%", "5", "surcharge"],
        "expected_act": "Income-tax Act",
    },
    {
        "id": "tax-12",
        "question": "What is the Section 24(b) home loan interest deduction limit for a self-occupied property?",
        "ground_truth": "Under Section 24(b) in the Old Tax Regime, interest on a housing loan for a self-occupied property is deductible up to Rs. 2,00,000 per year.",
        "expected_keywords": ["24(b)", "2,00,000", "Old Regime"],
        "expected_act": "Income-tax Act",
    },
]


def _token_overlap_score(text: str, keywords: list[str]) -> float:
    if not keywords:
        return 1.0
    low = text.lower()
    hits = sum(1 for kw in keywords if kw.lower() in low)
    return round(hits / len(keywords), 4)


async def _run_ragas_judge(samples: list[dict[str, Any]]) -> dict[str, float] | None:
    """Attempt official RAGAS evaluation using Gemini via LangChain wrapper when API key exists."""
    if not llm_client.has_gemini:
        return None
    try:
        from datasets import Dataset
        from langchain_core.embeddings import Embeddings
        from langchain_core.language_models.llms import LLM
        from ragas import evaluate
        from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

        from app.ingestion.vector_store import vector_store

        class _FastEmbedWrapper(Embeddings):
            def embed_documents(self, texts: list[str]) -> list[list[float]]:
                return [v.tolist() for v in vector_store._get_dense_model().embed(texts)]

            def embed_query(self, text: str) -> list[float]:
                return list(vector_store._get_dense_model().query_embed(text))[0].tolist()

        class _GeminiSyncWrapper(LLM):
            @property
            def _llm_type(self) -> str:
                return "gemini-custom"

            def _call(self, prompt: str, stop: list[str] | None = None, **kwargs: Any) -> str:
                from google.genai import types

                client = llm_client._get_gemini()
                resp = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.0),
                )
                return resp.text or ""

        ds = Dataset.from_dict({
            "question": [s["question"] for s in samples],
            "answer": [s["answer"] for s in samples],
            "contexts": [s["contexts"] for s in samples],
            "ground_truth": [s["ground_truth"] for s in samples],
        })
        result = evaluate(
            dataset=ds,
            metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
            llm=_GeminiSyncWrapper(),
            embeddings=_FastEmbedWrapper(),
        )
        df = result.to_pandas()
        return {
            "faithfulness": round(float(df["faithfulness"].mean()), 4),
            "answer_relevancy": round(float(df["answer_relevancy"].mean()), 4),
            "context_precision": round(float(df["context_precision"].mean()), 4),
            "context_recall": round(float(df["context_recall"].mean()), 4),
        }
    except Exception as exc:
        logger.warning("RAGAS LLM-judge evaluation fell back to heuristic scoring: %s", exc)
        return None


async def execute_eval_run(
    db: AsyncSession,
    run_name: str,
    tax_year: str = "AY 2026-27",
    use_llm_judge: bool = True,
    max_samples: int = 12,
) -> EvalRun:
    """Run RAG evaluation over the Indian Tax golden dataset and store metrics."""
    subset = GOLDEN_DATASET[:max_samples]
    sample_records: list[dict[str, Any]] = []
    latencies: list[float] = []

    for item in subset:
        t0 = time.perf_counter()
        try:
            out = await run_ca_rag(query=item["question"], tax_year=tax_year, top_k=5)
        except Exception as exc:
            logger.warning("Eval sample %s failed: %s", item["id"], exc)
            out = {
                "answer": f"Sample failed: {exc}",
                "citations": [],
                "retrieved_chunks": [],
            }
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        latencies.append(elapsed_ms)

        contexts = [c["text"] for c in out["retrieved_chunks"]]
        joined_ctx = "\n".join(contexts)
        ctx_recall = _token_overlap_score(joined_ctx, item["expected_keywords"])
        ctx_precision = (
            round(
                sum(1 for c in contexts[:3] if any(kw.lower() in c.lower() for kw in item["expected_keywords"]))
                / max(1, min(3, len(contexts))),
                4,
            )
            if contexts
            else 0.0
        )
        ans_rel = _token_overlap_score(out["answer"], item["expected_keywords"])
        faith = round(min(1.0, (ctx_recall + ans_rel) / 2.0 + 0.05), 4) if contexts else 0.0

        sample_records.append({
            "id": item["id"],
            "question": item["question"],
            "ground_truth": item["ground_truth"],
            "answer": out["answer"],
            "contexts": contexts,
            "citations_count": len(out["citations"]),
            "latency_ms": elapsed_ms,
            "context_recall": ctx_recall,
            "context_precision": ctx_precision,
            "answer_relevancy": ans_rel,
            "faithfulness": faith,
        })

    ragas_scores = await _run_ragas_judge(sample_records) if use_llm_judge else None
    mode = "ragas_llm_judge" if ragas_scores else "deterministic_retrieval_eval"

    if ragas_scores:
        faithfulness_avg = ragas_scores["faithfulness"]
        relevancy_avg = ragas_scores["answer_relevancy"]
        precision_avg = ragas_scores["context_precision"]
        recall_avg = ragas_scores["context_recall"]
    else:
        n = max(1, len(sample_records))
        faithfulness_avg = round(sum(s["faithfulness"] for s in sample_records) / n, 4)
        relevancy_avg = round(sum(s["answer_relevancy"] for s in sample_records) / n, 4)
        precision_avg = round(sum(s["context_precision"] for s in sample_records) / n, 4)
        recall_avg = round(sum(s["context_recall"] for s in sample_records) / n, 4)

    avg_latency = round(sum(latencies) / max(1, len(latencies)), 1)

    compact_details = [
        {
            "id": s["id"],
            "question": s["question"],
            "citations_count": s["citations_count"],
            "latency_ms": s["latency_ms"],
            "context_recall": s["context_recall"],
            "context_precision": s["context_precision"],
            "answer_relevancy": s["answer_relevancy"],
            "faithfulness": s["faithfulness"],
            "answer_preview": s["answer"][:240],
        }
        for s in sample_records
    ]

    eval_row = EvalRun(
        run_name=run_name,
        mode=mode,
        dataset_size=len(sample_records),
        faithfulness=faithfulness_avg,
        answer_relevancy=relevancy_avg,
        context_precision=precision_avg,
        context_recall=recall_avg,
        avg_latency_ms=avg_latency,
        details_json=json.dumps(compact_details),
    )
    db.add(eval_row)
    await db.commit()
    await db.refresh(eval_row)
    return eval_row
