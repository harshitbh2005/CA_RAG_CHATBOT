# ArthaCA — AI Chartered Accountant & Indian Tax Planning RAG

A production-grade **Hybrid RAG Chartered Accountant Assistant** built with **FastAPI**, **Next.js (TypeScript)**, **LangGraph**, **Qdrant**, **FastEmbed**, **FlashRank**, and **RAGAS**.

## Architecture Highlights

- **Hybrid Retrieval + Reranking**: Combines **Dense Semantic Search** (`BAAI/bge-small-en-v1.5`) and **Sparse Lexical Search** (`Qdrant/bm25`) via **Reciprocal Rank Fusion (RRF)** in Qdrant, followed by **Cross-Encoder Reranking** (`ms-marco-MiniLM-L-12-v2` via FlashRank) to accurately distinguish exact tax sections (`80C` vs `80CCD(1B)`, `115BAC`, `44ADA`, `CGST Sec 17(5)`).
- **Deterministic CA Tax Calculators (Tool Calling)**: Eliminates LLM arithmetic hallucinations by routing financial queries to verified Python engines:
  - **Old vs. New Tax Regime Comparator** (`AY 2025-26`, `AY 2026-27`, `Tax Year 2026-27`) with Section 87A rebate, marginal relief, surcharge, and 4% cess.
  - **HRA Exemption (Sec 10(13A) & Rule 2A)**
  - **Capital Gains Estimator (Sec 111A, 112A, 112, 50AA)**
  - **Presumptive Taxation (Sec 44AD / 44ADA)**
- **Real-Time SSE Streaming & PDF Citations**: Streams LangGraph pipeline stages and tokens to Next.js, with clickable source pills that open an embedded **PDF Page Viewer** directly to the cited page.
- **Automated RAGAS Evaluation Dashboard**: Benchmarks **Faithfulness**, **Answer Relevancy**, **Context Precision**, and **Context Recall** across a 12-question Indian Tax Golden Dataset (`/eval`).

## Tech Stack

- **Frontend**: Next.js 15 (App Router, TypeScript), Tailwind CSS, Recharts, React Markdown
- **Backend**: FastAPI, SQLAlchemy (Async PostgreSQL / SQLite), LangGraph, Google Gemini API (+ Groq fallback)
- **Vector Store & Retrieval**: Qdrant (Hybrid Dense + BM25), FastEmbed, FlashRank, PyMuPDF + pdfplumber
- **Evaluation & DevOps**: RAGAS, Pytest, Ruff, Docker Compose, GitHub Actions

## Quick Start

### Option 1: Docker Compose (Recommended for Full Stack)
```bash
cp .env.example .env
# Add your GEMINI_API_KEY (and optional GROQ_API_KEY) in .env
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`
- Qdrant Dashboard: `http://localhost:6333/dashboard`

### Option 2: Zero-Docker Local Development (Embedded Qdrant + SQLite)
1. **Backend**:
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   On startup, the backend automatically generates and indexes 4 multi-page Indian Tax & GST Reference PDFs into Qdrant.
