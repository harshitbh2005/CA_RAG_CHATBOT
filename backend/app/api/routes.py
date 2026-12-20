import json
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.llm import llm_client
from app.eval.benchmark import GOLDEN_DATASET, execute_eval_run
from app.ingestion.service import ingest_pdf_file, seed_sample_documents
from app.ingestion.vector_store import vector_store
from app.models.db import ChatMessage, ChatSession, DocumentRecord, EvalRun
from app.models.schemas import (
    CapitalGainsRequest,
    ChatMessageOut,
    ChatRequest,
    ChatSessionOut,
    DocumentOut,
    EvalRunOut,
    EvalRunRequest,
    FeedbackRequest,
    HRACalcRequest,
    PresumptiveTaxRequest,
    RegimeCompareRequest,
)
from app.rag.agent import stream_ca_rag
from app.tools.tax_calculators import (
    calculate_capital_gains,
    calculate_hra_exemption,
    calculate_presumptive_tax,
    compare_tax_regimes,
)

router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "llm_configured": llm_client.is_configured,
        "provider": "gemini" if llm_client.has_gemini else ("groq" if llm_client.has_groq else "offline_fallback"),
    }


# ---------------------------------------------------------------------------
# Chat & SSE Streaming
# ---------------------------------------------------------------------------
@router.post("/api/chat/stream")
async def chat_stream(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    if req.session_id:
        session = await db.get(ChatSession, req.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        title = req.message[:64] + ("..." if len(req.message) > 64 else "")
        session = ChatSession(title=title, tax_year=req.tax_year)
        db.add(session)
        await db.commit()
        await db.refresh(session)

    # Fetch recent session history before appending current turn
    hist_stmt = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
    )
    hist_rows = (await db.execute(hist_stmt)).scalars().all()
    history = [{"role": m.role, "content": m.content} for m in hist_rows[-8:]]

    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    await db.commit()

    session_id = session.id

    async def event_generator():
        t0 = time.perf_counter()
        yield f"event: session\ndata: {json.dumps({'session_id': session_id, 'title': session.title})}\n\n"

        final_answer = ""
        final_citations: list[dict] = []
        final_tools: list[dict] = []

        try:
            async for evt in stream_ca_rag(
                query=req.message,
                tax_year=req.tax_year,
                act_filter=req.act_filter,
                top_k=req.top_k,
                history=history,
            ):
                etype = evt["event"]
                edata = evt["data"]
                if etype == "citations":
                    final_citations = edata.get("citations", [])
                elif etype == "tool_calls":
                    final_tools = edata.get("tool_calls", [])
                elif etype == "complete":
                    final_answer = edata.get("answer", "")
                yield f"event: {etype}\ndata: {json.dumps(edata)}\n\n"
        except Exception as exc:
            err_payload = {"error": str(exc)}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"
            return

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        assistant_msg = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=final_answer,
            citations_json=json.dumps(final_citations),
            tool_calls_json=json.dumps(final_tools),
            latency_ms=latency_ms,
        )
        db.add(assistant_msg)
        await db.commit()
        await db.refresh(assistant_msg)

        yield f"event: saved\ndata: {json.dumps({'message_id': assistant_msg.id, 'latency_ms': latency_ms})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/api/sessions", response_model=list[ChatSessionOut])
async def list_sessions(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ChatSession).order_by(desc(ChatSession.updated_at)))).scalars().all()
    return rows


@router.get("/api/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
async def get_session_messages(session_id: str, db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
        )
    ).scalars().all()
    return [
        ChatMessageOut(
            id=m.id,
            session_id=m.session_id,
            role=m.role,
            content=m.content,
            citations=json.loads(m.citations_json or "[]"),
            tool_calls=json.loads(m.tool_calls_json or "[]"),
            feedback=m.feedback,
            latency_ms=m.latency_ms,
            created_at=m.created_at,
        )
        for m in rows
    ]


@router.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    await db.delete(session)
    await db.commit()
    return {"deleted": True}


@router.post("/api/messages/{message_id}/feedback")
async def submit_feedback(message_id: str, body: FeedbackRequest, db: AsyncSession = Depends(get_db)):
    msg = await db.get(ChatMessage, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.feedback = body.feedback
    await db.commit()
    return {"id": msg.id, "feedback": msg.feedback}


# ---------------------------------------------------------------------------
# Documents & Ingestion
# ---------------------------------------------------------------------------
@router.get("/api/documents", response_model=list[DocumentOut])
async def list_documents(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(DocumentRecord).order_by(desc(DocumentRecord.created_at)))).scalars().all()
    return rows


@router.post("/api/documents/seed", response_model=list[DocumentOut])
async def seed_documents(db: AsyncSession = Depends(get_db)):
    return await seed_sample_documents(db)


@router.post("/api/documents/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(""),
    act: str = Form("Income-tax Act"),
    tax_year: str = Form("AY 2026-27"),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    doc_title = title.strip() or Path(file.filename).stem.replace("_", " ")
    with NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        record = await ingest_pdf_file(
            db=db,
            source_path=tmp_path,
            filename=file.filename,
            title=doc_title,
            act=act,
            tax_year=tax_year,
            copy_to_uploads=True,
        )
        return record
    finally:
        tmp_path.unlink(missing_ok=True)


@router.get("/api/documents/{doc_id}/file")
async def get_document_file(doc_id: str, db: AsyncSession = Depends(get_db)):
    doc = await db.get(DocumentRecord, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    path = Path(doc.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk")
    return FileResponse(path, media_type="application/pdf", filename=doc.filename)


@router.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    doc = await db.get(DocumentRecord, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    vector_store.delete_document(doc_id)
    Path(doc.file_path).unlink(missing_ok=True)
    await db.delete(doc)
    await db.commit()
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Deterministic CA Calculators
# ---------------------------------------------------------------------------
@router.post("/api/calculators/regime-compare")
async def api_compare_regimes(req: RegimeCompareRequest):
    return compare_tax_regimes(**req.model_dump())


@router.post("/api/calculators/hra")
async def api_calc_hra(req: HRACalcRequest):
    return calculate_hra_exemption(**req.model_dump())


@router.post("/api/calculators/capital-gains")
async def api_calc_capital_gains(req: CapitalGainsRequest):
    return calculate_capital_gains(**req.model_dump())


@router.post("/api/calculators/presumptive")
async def api_calc_presumptive(req: PresumptiveTaxRequest):
    return calculate_presumptive_tax(**req.model_dump())


# ---------------------------------------------------------------------------
# RAGAS Evaluation Dashboard
# ---------------------------------------------------------------------------
@router.get("/api/eval/dataset")
async def get_eval_dataset():
    return GOLDEN_DATASET


@router.get("/api/eval/runs", response_model=list[EvalRunOut])
async def list_eval_runs(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(EvalRun).order_by(desc(EvalRun.created_at)))).scalars().all()
    return [
        EvalRunOut(
            id=r.id,
            run_name=r.run_name,
            mode=r.mode,
            dataset_size=r.dataset_size,
            faithfulness=r.faithfulness,
            answer_relevancy=r.answer_relevancy,
            context_precision=r.context_precision,
            context_recall=r.context_recall,
            avg_latency_ms=r.avg_latency_ms,
            details=json.loads(r.details_json or "[]"),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/api/eval/run", response_model=EvalRunOut)
async def trigger_eval_run(req: EvalRunRequest, db: AsyncSession = Depends(get_db)):
    r = await execute_eval_run(
        db=db,
        run_name=req.run_name,
        tax_year=req.tax_year,
        use_llm_judge=req.use_llm_judge,
        max_samples=req.max_samples,
    )
    return EvalRunOut(
        id=r.id,
        run_name=r.run_name,
        mode=r.mode,
        dataset_size=r.dataset_size,
        faithfulness=r.faithfulness,
        answer_relevancy=r.answer_relevancy,
        context_precision=r.context_precision,
        context_recall=r.context_recall,
        avg_latency_ms=r.avg_latency_ms,
        details=json.loads(r.details_json or "[]"),
        created_at=r.created_at,
    )
