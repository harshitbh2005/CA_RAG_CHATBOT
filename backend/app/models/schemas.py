from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    index: int
    doc_id: str
    title: str
    filename: str
    act: str
    tax_year: str
    section: str = ""
    page: int = 1
    score: float = 0.0
    snippet: str


class ToolCallResult(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(..., min_length=1, max_length=4000)
    tax_year: str = Field(default="AY 2025-26")
    act_filter: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)


class FeedbackRequest(BaseModel):
    feedback: Literal[1, -1]


class ChatMessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    citations: list[Citation] = []
    tool_calls: list[ToolCallResult] = []
    feedback: int | None = None
    latency_ms: float | None = None
    created_at: datetime


class ChatSessionOut(BaseModel):
    id: str
    title: str
    tax_year: str
    created_at: datetime
    updated_at: datetime


class DocumentOut(BaseModel):
    id: str
    filename: str
    title: str
    act: str
    tax_year: str
    total_pages: int
    chunk_count: int
    status: str
    created_at: datetime


class RegimeCompareRequest(BaseModel):
    tax_year: Literal["AY 2025-26", "AY 2026-27", "Tax Year 2026-27"] = "AY 2026-27"
    gross_salary: float = Field(..., ge=0)
    other_income: float = Field(default=0.0, ge=0)
    age_category: Literal["below_60", "senior_60_80", "super_senior_80_plus"] = "below_60"
    deduction_80c: float = Field(default=0.0, ge=0)
    deduction_80d: float = Field(default=0.0, ge=0)
    deduction_80ccd_1b: float = Field(default=0.0, ge=0)
    hra_exemption: float = Field(default=0.0, ge=0)
    home_loan_interest_24b: float = Field(default=0.0, ge=0)
    employer_nps_80ccd_2: float = Field(default=0.0, ge=0)


class HRACalcRequest(BaseModel):
    basic_salary_annual: float = Field(..., ge=0)
    da_annual: float = Field(default=0.0, ge=0)
    hra_received_annual: float = Field(..., ge=0)
    rent_paid_annual: float = Field(..., ge=0)
    is_metro: bool = True


class CapitalGainsRequest(BaseModel):
    asset_type: Literal["listed_equity", "unlisted_shares", "real_estate", "debt_mf", "gold"]
    purchase_price: float = Field(..., ge=0)
    sale_price: float = Field(..., ge=0)
    holding_months: int = Field(..., ge=0)
    transfer_expenses: float = Field(default=0.0, ge=0)
    other_ltcg_equity_this_year: float = Field(default=0.0, ge=0)


class PresumptiveTaxRequest(BaseModel):
    scheme: Literal["44AD", "44ADA"]
    gross_receipts: float = Field(..., ge=0)
    digital_receipts_ratio: float = Field(default=1.0, ge=0.0, le=1.0)
    declared_profit_rate: float | None = Field(default=None, ge=0.0, le=1.0)


class EvalRunRequest(BaseModel):
    run_name: str = "Hybrid RAG Benchmark"
    tax_year: str = "AY 2026-27"
    use_llm_judge: bool = True
    max_samples: int = Field(default=12, ge=1, le=30)


class EvalRunOut(BaseModel):
    id: str
    run_name: str
    mode: str
    dataset_size: int
    faithfulness: float
    answer_relevancy: float
    context_precision: float
    context_recall: float
    avg_latency_ms: float
    details: list[dict[str, Any]] = []
    created_at: datetime
