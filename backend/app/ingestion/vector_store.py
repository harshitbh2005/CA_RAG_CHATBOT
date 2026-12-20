import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

from qdrant_client import QdrantClient, models

from app.core.config import settings
from app.ingestion.parser import ParsedChunk

logger = logging.getLogger(__name__)

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"


class HybridVectorStore:
    """Qdrant-backed Hybrid Search (Dense + BM25) with Cross-Encoder Reranking."""

    def __init__(self) -> None:
        self._client: QdrantClient | None = None
        self._dense_model: Any = None
        self._sparse_model: Any = None
        self._reranker: Any = None
        self._dense_dim: int | None = None

    def get_client(self) -> QdrantClient:
        if self._client is None:
            if settings.qdrant_mode == "local":
                local_path = Path(settings.qdrant_local_path)
                local_path.mkdir(parents=True, exist_ok=True)
                self._client = QdrantClient(path=str(local_path))
            else:
                self._client = QdrantClient(
                    url=settings.qdrant_url,
                    api_key=settings.qdrant_api_key or None,
                )
        return self._client

    def _get_dense_model(self) -> Any:
        if self._dense_model is None:
            from fastembed import TextEmbedding

            self._dense_model = TextEmbedding(model_name=settings.embedding_model)
        return self._dense_model

    def _get_sparse_model(self) -> Any:
        if self._sparse_model is None:
            from fastembed import SparseTextEmbedding

            self._sparse_model = SparseTextEmbedding(model_name=settings.sparse_model)
        return self._sparse_model

    def _get_reranker(self) -> Any:
        if self._reranker is None:
            from flashrank import Ranker

            self._reranker = Ranker(model_name=settings.reranker_model)
        return self._reranker

    def _get_dense_dim(self) -> int:
        if self._dense_dim is None:
            sample = list(self._get_dense_model().embed(["Indian Income Tax"]))[0]
            self._dense_dim = len(sample)
        return self._dense_dim

    def ensure_collection(self) -> None:
        client = self.get_client()
        if client.collection_exists(settings.qdrant_collection):
            return

        dim = self._get_dense_dim()
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config={
                DENSE_VECTOR_NAME: models.VectorParams(
                    size=dim,
                    distance=models.Distance.COSINE,
                )
            },
            sparse_vectors_config={
                SPARSE_VECTOR_NAME: models.SparseVectorParams(
                    modifier=models.Modifier.IDF,
                )
            },
        )
        logger.info("Created Qdrant hybrid collection '%s' (dim=%d)", settings.qdrant_collection, dim)

    def index_chunks(self, chunks: list[ParsedChunk]) -> int:
        """Embed chunks into dense + sparse vectors and upsert into Qdrant."""
        if not chunks:
            return 0

        self.ensure_collection()
        texts = [c.text for c in chunks]
        dense_vectors = list(self._get_dense_model().embed(texts))
        sparse_vectors = list(self._get_sparse_model().embed(texts))

        points: list[models.PointStruct] = []
        for chunk, d_vec, s_vec in zip(chunks, dense_vectors, sparse_vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector={
                        DENSE_VECTOR_NAME: d_vec.tolist(),
                        SPARSE_VECTOR_NAME: models.SparseVector(
                            indices=s_vec.indices.tolist(),
                            values=s_vec.values.tolist(),
                        ),
                    },
                    payload={
                        "doc_id": chunk.doc_id,
                        "chunk_index": chunk.chunk_index,
                        "title": chunk.title,
                        "filename": chunk.filename,
                        "act": chunk.act,
                        "tax_year": chunk.tax_year,
                        "section": chunk.section,
                        "page": chunk.page,
                        "text": chunk.text,
                    },
                )
            )

        client = self.get_client()
        batch_size = 64
        for i in range(0, len(points), batch_size):
            client.upsert(
                collection_name=settings.qdrant_collection,
                points=points[i : i + batch_size],
            )
        return len(points)

    def delete_document(self, doc_id: str) -> None:
        client = self.get_client()
        if not client.collection_exists(settings.qdrant_collection):
            return
        client.delete(
            collection_name=settings.qdrant_collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="doc_id",
                            match=models.MatchValue(value=doc_id),
                        )
                    ]
                )
            ),
        )

    def hybrid_search(
        self,
        query: str,
        top_k: int = 5,
        prefetch_limit: int = 20,
        tax_year: str | None = None,
        act_filter: str | None = None,
        use_reranker: bool = True,
    ) -> list[dict[str, Any]]:
        """Run Dense + BM25 hybrid retrieval with RRF fusion and Cross-Encoder reranking."""
        client = self.get_client()
        if not client.collection_exists(settings.qdrant_collection):
            return []

        must_conditions: list[models.Condition] = []
        if tax_year and tax_year.lower() != "all":
            must_conditions.append(
                models.FieldCondition(
                    key="tax_year",
                    match=models.MatchValue(value=tax_year),
                )
            )
        if act_filter and act_filter.lower() != "all":
            must_conditions.append(
                models.FieldCondition(
                    key="act",
                    match=models.MatchValue(value=act_filter),
                )
            )
        qdrant_filter = models.Filter(must=must_conditions) if must_conditions else None

        dense_q = list(self._get_dense_model().query_embed(query))[0].tolist()
        sparse_q = list(self._get_sparse_model().query_embed(query))[0]

        results = client.query_points(
            collection_name=settings.qdrant_collection,
            prefetch=[
                models.Prefetch(
                    query=dense_q,
                    using=DENSE_VECTOR_NAME,
                    limit=prefetch_limit,
                    filter=qdrant_filter,
                ),
                models.Prefetch(
                    query=models.SparseVector(
                        indices=sparse_q.indices.tolist(),
                        values=sparse_q.values.tolist(),
                    ),
                    using=SPARSE_VECTOR_NAME,
                    limit=prefetch_limit,
                    filter=qdrant_filter,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=prefetch_limit,
            with_payload=True,
        )

        # Fallback without strict tax_year filter if nothing matched for that specific year
        if not results.points and tax_year and tax_year.lower() != "all":
            fallback_filter = (
                models.Filter(
                    must=[
                        models.FieldCondition(
                            key="act",
                            match=models.MatchValue(value=act_filter),
                        )
                    ]
                )
                if act_filter and act_filter.lower() != "all"
                else None
            )
            results = client.query_points(
                collection_name=settings.qdrant_collection,
                prefetch=[
                    models.Prefetch(
                        query=dense_q,
                        using=DENSE_VECTOR_NAME,
                        limit=prefetch_limit,
                        filter=fallback_filter,
                    ),
                    models.Prefetch(
                        query=models.SparseVector(
                            indices=sparse_q.indices.tolist(),
                            values=sparse_q.values.tolist(),
                        ),
                        using=SPARSE_VECTOR_NAME,
                        limit=prefetch_limit,
                        filter=fallback_filter,
                    ),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=prefetch_limit,
                with_payload=True,
            )

        candidates: list[dict[str, Any]] = []
        for idx, pt in enumerate(results.points):
            payload = pt.payload or {}
            candidates.append({
                "id": idx,
                "point_id": str(pt.id),
                "score": float(pt.score or 0.0),
                "doc_id": payload.get("doc_id", ""),
                "title": payload.get("title", "Tax Reference"),
                "filename": payload.get("filename", ""),
                "act": payload.get("act", "Income-tax Act"),
                "tax_year": payload.get("tax_year", ""),
                "section": payload.get("section", ""),
                "page": int(payload.get("page", 1)),
                "text": payload.get("text", ""),
            })

        if not candidates:
            return []

        if use_reranker and len(candidates) > 1:
            try:
                from flashrank import RerankRequest

                ranker = self._get_reranker()
                passages = [{"id": c["id"], "text": c["text"]} for c in candidates]
                reranked = ranker.rerank(RerankRequest(query=query, passages=passages))
                by_id = {c["id"]: c for c in candidates}
                ordered: list[dict[str, Any]] = []
                for item in reranked[:top_k]:
                    match = by_id[item["id"]]
                    match["score"] = round(float(item["score"]), 4)
                    ordered.append(match)
                return ordered
            except Exception as exc:
                logger.warning("Reranker failed, falling back to RRF order: %s", exc)

        return candidates[:top_k]


vector_store = HybridVectorStore()
