import json
import logging
import re
from collections.abc import AsyncIterator
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.core.llm import llm_client
from app.ingestion.vector_store import vector_store
from app.models.schemas import Citation, ToolCallResult
from app.tools.tax_calculators import (
    calculate_capital_gains,
    calculate_hra_exemption,
    calculate_presumptive_tax,
    compare_tax_regimes,
)

logger = logging.getLogger(__name__)

CA_SYSTEM_PROMPT = """You are ArthaCA, a senior Indian Chartered Accountant (CA) and Tax Planning Advisor.
Your job is to give accurate, actionable, well-structured Indian Income Tax and GST guidance strictly grounded in the retrieved reference context and deterministic tool calculations provided below.

RULES:
1. Ground every legal rule, limit, slab, or section number in the provided [Context Sources]. Cite sources inline using [1], [2], etc. matching the source index.
2. NEVER do mental arithmetic when [Calculator Tool Results] are provided — always quote the exact numbers from the tool outputs.
3. Explicitly mention the Assessment Year / Tax Year being applied (e.g., AY 2025-26 vs AY 2026-27 / Tax Year 2026-27).
4. If the retrieved context does not cover the user's question, state clearly what is missing rather than guessing.
5. Structure longer advisory answers cleanly:
   - **Quick Verdict / Summary**
   - **Applicable Tax Provisions & Citations**
   - **Calculation Breakdown** (if numbers were analyzed)
   - **CA Tax-Saving Opportunities**
   - *Disclaimer: Informational guidance based on indexed tax documents; consult a practicing CA for formal filing.*
"""


class AgentState(TypedDict):
    query: str
    tax_year: str
    act_filter: str | None
    top_k: int
    history: list[dict[str, str]]
    search_query: str
    tool_requests: list[dict[str, Any]]
    retrieved_chunks: list[dict[str, Any]]
    citations: list[Citation]
    tool_results: list[ToolCallResult]
    answer: str


def _parse_indian_amount(text: str, default: float = 0.0) -> float:
    """Parse expressions like '18L', '18 lakh', '1.5 cr', '25,000' into INR float."""
    cleaned = text.lower().replace(",", "").replace("₹", "").replace("rs.", "").replace("rs", "").strip()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(cr|crore|l|lac|lakh|lakhs|k)?", cleaned)
    if not m:
        return default
    val = float(m.group(1))
    unit = m.group(2) or ""
    if unit in ("cr", "crore"):
        return val * 10_000_000
    if unit in ("l", "lac", "lakh", "lakhs"):
        return val * 100_000
    if unit == "k":
        return val * 1_000
    return val


def _heuristic_route(query: str, tax_year: str) -> tuple[str, list[dict[str, Any]]]:
    """Fast deterministic router & parameter extractor when LLM routing isn't used or unavailable."""
    q_lower = query.lower()
    tools: list[dict[str, Any]] = []

    # Detect Old vs New regime comparison intent
    if any(k in q_lower for k in ("old vs new", "new vs old", "which regime", "tax on", "salary", "ctc", "compare regime")):
        sal_match = re.search(
            r"(?:salary|ctc|earn|income|package|make)[^\d]{0,18}(\d+(?:\.\d+)?\s*(?:cr|crore|l|lac|lakh|lakhs|k)?)",
            q_lower,
        )
        if sal_match:
            gross = _parse_indian_amount(sal_match.group(1))
            if gross > 0:
                c80_match = re.search(r"80c[^\d]{0,12}(\d+(?:\.\d+)?\s*(?:l|lac|lakh|k)?)", q_lower)
                d80_match = re.search(r"80d[^\d]{0,12}(\d+(?:\.\d+)?\s*(?:l|lac|lakh|k)?)", q_lower)
                nps_match = re.search(r"(?:nps|80ccd)[^\d]{0,12}(\d+(?:\.\d+)?\s*(?:l|lac|lakh|k)?)", q_lower)
                tools.append({
                    "tool_name": "compare_tax_regimes",
                    "arguments": {
                        "tax_year": tax_year if tax_year in ("AY 2025-26", "AY 2026-27", "Tax Year 2026-27") else "AY 2026-27",
                        "gross_salary": gross,
                        "deduction_80c": _parse_indian_amount(c80_match.group(1)) if c80_match else 0.0,
                        "deduction_80d": _parse_indian_amount(d80_match.group(1)) if d80_match else 0.0,
                        "deduction_80ccd_1b": _parse_indian_amount(nps_match.group(1)) if nps_match else 0.0,
                    },
                })

    if "44ada" in q_lower or "44ad" in q_lower or "presumptive" in q_lower or "freelanc" in q_lower:
        rec_match = re.search(
            r"(?:receipt|turnover|revenue|earn|income|freelance)[^\d]{0,20}(\d+(?:\.\d+)?\s*(?:cr|crore|l|lac|lakh|lakhs|k)?)",
            q_lower,
        )
        if rec_match:
            amt = _parse_indian_amount(rec_match.group(1))
            if amt > 0:
                tools.append({
                    "tool_name": "calculate_presumptive_tax",
                    "arguments": {
                        "scheme": "44AD" if "44ad " in q_lower or q_lower.endswith("44ad") else "44ADA",
                        "gross_receipts": amt,
                    },
                })

    return query, tools


async def _analyze_node(state: AgentState) -> dict[str, Any]:
    """Rewrite query for hybrid tax retrieval and identify deterministic calculator calls."""
    query = state["query"]
    tax_year = state["tax_year"]

    if not llm_client.is_configured:
        search_q, tool_reqs = _heuristic_route(query, tax_year)
        return {"search_query": search_q, "tool_requests": tool_reqs}

    router_system = """You are a query planner for an Indian Chartered Accountant RAG assistant.
Given the user question and selected tax_year, return JSON with:
1. "search_query": an expanded keyword-rich query including relevant Indian tax section numbers (e.g., 115BAC, 80C, 80D, 10(13A), 112A, 44ADA, CGST Sec 22) for hybrid BM25+vector search.
2. "tool_calls": a list (possibly empty) of deterministic calculator calls if the user gave concrete numbers to compute.
Supported tools:
- compare_tax_regimes(tax_year, gross_salary, other_income, deduction_80c, deduction_80d, deduction_80ccd_1b, hra_exemption, home_loan_interest_24b, employer_nps_80ccd_2)
- calculate_hra_exemption(basic_salary_annual, hra_received_annual, rent_paid_annual, da_annual, is_metro)
- calculate_capital_gains(asset_type, purchase_price, sale_price, holding_months, transfer_expenses) where asset_type in ["listed_equity", "unlisted_shares", "real_estate", "debt_mf", "gold"]
- calculate_presumptive_tax(scheme, gross_receipts, digital_receipts_ratio) where scheme in ["44AD", "44ADA"]
Convert lakhs/crores into full INR numbers (1 lakh = 100000, 1 crore = 10000000)."""

    try:
        plan = await llm_client.generate_json(
            system_prompt=router_system,
            user_prompt=f"Tax Year: {tax_year}\nUser Question: {query}",
            temperature=0.0,
        )
        search_q = plan.get("search_query") or query
        tool_reqs = plan.get("tool_calls") or []
        return {"search_query": search_q, "tool_requests": tool_reqs}
    except Exception as exc:
        logger.warning("LLM router fallback triggered: %s", exc)
        search_q, tool_reqs = _heuristic_route(query, tax_year)
        return {"search_query": search_q, "tool_requests": tool_reqs}


async def _retrieve_node(state: AgentState) -> dict[str, Any]:
    """Run Qdrant hybrid search (Dense + BM25) and Cross-Encoder reranking."""
    chunks = vector_store.hybrid_search(
        query=state["search_query"],
        top_k=state["top_k"],
        tax_year=state["tax_year"],
        act_filter=state["act_filter"],
        use_reranker=settings.use_reranker,
    )
    citations = [
        Citation(
            index=idx + 1,
            doc_id=c["doc_id"],
            title=c["title"],
            filename=c["filename"],
            act=c["act"],
            tax_year=c["tax_year"],
            section=c["section"],
            page=c["page"],
            score=c["score"],
            snippet=c["text"][:320],
        )
        for idx, c in enumerate(chunks)
    ]
    return {"retrieved_chunks": chunks, "citations": citations}


async def _tools_node(state: AgentState) -> dict[str, Any]:
    """Execute deterministic Indian tax calculation tools."""
    tool_map = {
        "compare_tax_regimes": compare_tax_regimes,
        "calculate_hra_exemption": calculate_hra_exemption,
        "calculate_capital_gains": calculate_capital_gains,
        "calculate_presumptive_tax": calculate_presumptive_tax,
    }
    executed: list[ToolCallResult] = []
    for req in state["tool_requests"]:
        name = req.get("tool_name") or req.get("name", "")
        args = req.get("arguments") or {}
        fn = tool_map.get(name)
        if not fn:
            continue
        try:
            if name == "compare_tax_regimes" and "tax_year" not in args:
                args["tax_year"] = state["tax_year"]
            res = fn(**args)
            executed.append(ToolCallResult(tool_name=name, arguments=args, result=res))
        except Exception as exc:
            logger.warning("Tool '%s' execution failed: %s", name, exc)
    return {"tool_results": executed}


def _build_synthesis_prompt(state: AgentState) -> str:
    context_blocks = []
    for c in state["citations"]:
        full_chunk = next((x["text"] for x in state["retrieved_chunks"] if x["doc_id"] == c.doc_id and x["page"] == c.page), c.snippet)
        context_blocks.append(f"[{c.index}] ({c.title}, {c.section}, Page {c.page}, {c.tax_year}):\n{full_chunk}")

    context_text = "\n\n".join(context_blocks) if context_blocks else "No matching reference chunks retrieved."
    tools_text = (
        json.dumps([t.model_dump() for t in state["tool_results"]], indent=2)
        if state["tool_results"]
        else "None"
    )
    history_lines = [f"{m['role'].upper()}: {m['content']}" for m in state["history"][-6:]]
    history_text = "\n".join(history_lines) if history_lines else "None"

    return (
        f"Active Tax Year Filter: {state['tax_year']}\n\n"
        f"[Recent Conversation]\n{history_text}\n\n"
        f"[Context Sources]\n{context_text}\n\n"
        f"[Calculator Tool Results]\n{tools_text}\n\n"
        f"[User Question]\n{state['query']}"
    )


def _offline_fallback_answer(state: AgentState) -> str:
    parts = [
        "**LLM API key not configured** — showing verified retrieval & calculator outputs directly from the RAG pipeline:\n"
    ]
    if state["tool_results"]:
        parts.append("### Deterministic Calculation Results")
        for t in state["tool_results"]:
            parts.append(f"- **{t.tool_name}**:\n```json\n{json.dumps(t.result, indent=2)}\n```")
    if state["citations"]:
        parts.append("### Top Retrieved Reference Provisions")
        for c in state["citations"]:
            parts.append(f"- **[{c.index}] {c.title}** ({c.section}, Page {c.page}) — {c.snippet}...")
    else:
        parts.append("No documents matched in Qdrant. Try seeding or uploading tax PDFs first.")
    parts.append("\n*Add `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env` for full conversational CA synthesis.*")
    return "\n\n".join(parts)


async def _synthesize_node(state: AgentState) -> dict[str, Any]:
    if not llm_client.is_configured:
        return {"answer": _offline_fallback_answer(state)}

    user_prompt = _build_synthesis_prompt(state)
    answer = await llm_client.generate_text(
        system_prompt=CA_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.2,
    )
    return {"answer": answer}


def build_rag_graph():
    graph = StateGraph(AgentState)
    graph.add_node("analyze", _analyze_node)
    graph.add_node("retrieve", _retrieve_node)
    graph.add_node("run_tools", _tools_node)
    graph.add_node("synthesize", _synthesize_node)

    graph.add_edge(START, "analyze")
    graph.add_edge("analyze", "retrieve")
    graph.add_edge("retrieve", "run_tools")
    graph.add_edge("run_tools", "synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


rag_graph = build_rag_graph()


async def run_ca_rag(
    query: str,
    tax_year: str = "AY 2026-27",
    act_filter: str | None = None,
    top_k: int = 5,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Run the full non-streaming LangGraph CA RAG pipeline (used by eval & API)."""
    initial_state: AgentState = {
        "query": query,
        "tax_year": tax_year,
        "act_filter": act_filter,
        "top_k": top_k,
        "history": history or [],
        "search_query": query,
        "tool_requests": [],
        "retrieved_chunks": [],
        "citations": [],
        "tool_results": [],
        "answer": "",
    }
    final_state = await rag_graph.ainvoke(initial_state)
    return {
        "answer": final_state["answer"],
        "citations": final_state["citations"],
        "tool_results": final_state["tool_results"],
        "retrieved_chunks": final_state["retrieved_chunks"],
        "search_query": final_state["search_query"],
    }


async def stream_ca_rag(
    query: str,
    tax_year: str = "AY 2026-27",
    act_filter: str | None = None,
    top_k: int = 5,
    history: list[dict[str, str]] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Run LangGraph retrieval & tool stages, then stream final CA advisory via SSE events."""
    state: AgentState = {
        "query": query,
        "tax_year": tax_year,
        "act_filter": act_filter,
        "top_k": top_k,
        "history": history or [],
        "search_query": query,
        "tool_requests": [],
        "retrieved_chunks": [],
        "citations": [],
        "tool_results": [],
        "answer": "",
    }

    yield {"event": "status", "data": {"stage": "Analyzing tax query & routing tools..."}}
    analyzed = await _analyze_node(state)
    state.update(analyzed)

    yield {"event": "status", "data": {"stage": f"Running hybrid search (Dense + BM25 + Rerank) for '{state['search_query'][:60]}'..."}}
    retrieved = await _retrieve_node(state)
    state.update(retrieved)
    yield {
        "event": "citations",
        "data": {"citations": [c.model_dump() for c in state["citations"]]},
    }

    if state["tool_requests"]:
        yield {"event": "status", "data": {"stage": "Running deterministic CA tax calculators..."}}
    tooled = await _tools_node(state)
    state.update(tooled)
    if state["tool_results"]:
        yield {
            "event": "tool_calls",
            "data": {"tool_calls": [t.model_dump() for t in state["tool_results"]]},
        }

    yield {"event": "status", "data": {"stage": "Synthesizing grounded CA advisory..."}}

    if not llm_client.is_configured:
        fallback = _offline_fallback_answer(state)
        yield {"event": "token", "data": {"token": fallback}}
        yield {"event": "complete", "data": {"answer": fallback}}
        return

    full_answer_parts: list[str] = []
    user_prompt = _build_synthesis_prompt(state)
    async for token in llm_client.stream_text(
        system_prompt=CA_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.2,
    ):
        full_answer_parts.append(token)
        yield {"event": "token", "data": {"token": token}}

    yield {"event": "complete", "data": {"answer": "".join(full_answer_parts)}}
