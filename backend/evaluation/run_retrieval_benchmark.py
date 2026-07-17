import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import get_settings
from app.llm.client import LLMClient
from app.rag.splitter import split_resume
from evaluation.metrics import retrieval_metrics

EVALUATION_DIR = Path(__file__).resolve().parent
DATASET_PATH = EVALUATION_DIR / "retrieval_dataset.json"
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "docs" / "evaluation" / "retrieval.json"
K_VALUES = (1, 2, 4, 6)


async def embed_in_batches(
    client: LLMClient,
    texts: list[str],
    size: int = 10,
) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), size):
        vectors.extend(await client.embed(texts[start : start + size]))
    return vectors


def rank_document_ids(
    query_vector: list[float],
    chunk_vectors: np.ndarray,
    chunk_document_ids: list[str],
) -> list[str]:
    query = np.asarray(query_vector, dtype=np.float32)
    query_norm = np.linalg.norm(query)
    chunk_norms = np.linalg.norm(chunk_vectors, axis=1)
    similarities = (chunk_vectors @ query) / np.maximum(chunk_norms * query_norm, 1e-12)
    order = np.argsort(-similarities)
    return [chunk_document_ids[index] for index in order]


async def run() -> dict[str, Any]:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    settings = get_settings()
    benchmark_settings = settings.model_copy(
        update={"resume_chunk_size": 180, "resume_chunk_overlap": 30}
    )
    client = LLMClient(settings)

    chunks: list[str] = []
    chunk_document_ids: list[str] = []
    for document in dataset["documents"]:
        document_chunks = split_resume(document["content"], benchmark_settings)
        chunks.extend(document_chunks)
        chunk_document_ids.extend([document["id"]] * len(document_chunks))

    queries = [item["query"] for item in dataset["queries"]]
    embedding_started = time.perf_counter()
    chunk_embeddings = await embed_in_batches(client, chunks)
    query_embeddings = await embed_in_batches(client, queries)
    embedding_ms = round((time.perf_counter() - embedding_started) * 1000, 2)

    chunk_matrix = np.asarray(chunk_embeddings, dtype=np.float32)
    rankings: list[list[str]] = []
    retrieval_times = []
    for vector in query_embeddings:
        started = time.perf_counter()
        rankings.append(rank_document_ids(vector, chunk_matrix, chunk_document_ids))
        retrieval_times.append((time.perf_counter() - started) * 1000)

    expected = [item["expected_document_id"] for item in dataset["queries"]]
    metrics = retrieval_metrics(rankings, expected, K_VALUES)
    result = {
        "dataset_version": dataset["version"],
        "generated_at": datetime.now(UTC).isoformat(),
        "embedding_model": settings.embedding_model,
        "documents": len(dataset["documents"]),
        "queries": len(dataset["queries"]),
        "chunks": len(chunks),
        "chunk_size": benchmark_settings.resume_chunk_size,
        "chunk_overlap": benchmark_settings.resume_chunk_overlap,
        "metrics": metrics,
        "embedding_total_ms": embedding_ms,
        "retrieval_p50_ms": round(float(np.percentile(retrieval_times, 50)), 4),
        "retrieval_p95_ms": round(float(np.percentile(retrieval_times, 95)), 4),
        "notes": "Synthetic benchmark; cosine ranking matches the PGVector retrieval metric.",
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
