import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings
from app.core.database import async_session_maker, init_db
from app.ingestion.service import seed_sample_documents

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    try:
        async with async_session_maker() as db:
            seeded = await seed_sample_documents(db)
            if seeded:
                logger.info("Seeded %d Indian tax reference PDFs into Qdrant.", len(seeded))
    except Exception as exc:
        logger.warning("Startup sample document seeding skipped/deferred: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Hybrid RAG Indian Chartered Accountant & Tax Planning Assistant",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
