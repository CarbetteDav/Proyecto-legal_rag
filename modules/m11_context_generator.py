"""
Módulo 11 — Generador de Contexto para LLM
Vector Search · BM25 · Metadata · Knowledge Graph · Reranking Híbrido
RAG Jurídico · Gemma 4 + Ollama
"""

import json
from pathlib import Path
from typing import Optional
import numpy as np
import yaml

from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue


# ── Configuración ─────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CFG = _load_config()
CFG_QDRANT = CFG["qdrant"]
CFG_RANK = CFG["reranking"]
CFG_EMB = CFG["embeddings"]


# ── Clientes ──────────────────────────────────────────────────────────────────

_embedder: Optional[SentenceTransformer] = None
_qdrant: Optional[QdrantClient] = None


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        print("[Embedder] Cargando modelo...")
        _embedder = SentenceTransformer(CFG_EMB["model"])
    return _embedder


def get_qdrant() -> QdrantClient:
    global _qdrant
    if _qdrant is None:
        _qdrant = QdrantClient(
            host=CFG_QDRANT["host"],
            port=CFG_QDRANT["port"]
        )
    return _qdrant


# ── Nivel 1 — Búsqueda Vectorial ─────────────────────────────────────────────

def buscar_vectorial(
    query: str,
    estado: Optional[str] = None,
    nomenclatura: Optional[str] = None,
    materia: Optional[str] = None,
    top_k: int = 20
) -> list[dict]:
    """Recupera chunks por similitud semántica con filtros de metadata."""
    embedder = get_embedder()
    qdrant = get_qdrant()

    vector = embedder.encode(query).tolist()

    # ── Construir filtros ─────────────────────────────────────────────────────
    condiciones = [
        FieldCondition(key="vigencia", match=MatchValue(value="Vigente"))
    ]
    if estado:
        condiciones.append(FieldCondition(key="estado", match=MatchValue(value=estado)))
    if nomenclatura:
        condiciones.append(FieldCondition(key="nomenclatura", match=MatchValue(value=nomenclatura)))
    if materia:
        condiciones.append(FieldCondition(key="materia", match=MatchValue(value=materia)))

    filtro = Filter(must=condiciones) if condiciones else None

    resultados = qdrant.search(
        collection_name=CFG_QDRANT["collection"],
        query_vector=vector,
        limit=top_k,
        query_filter=filtro,
        with_payload=True
    )

    chunks = []
    for r in resultados:
        payload = r.payload or {}
        payload["_score_coseno"] = float(r.score)
        payload["_kg_depth"] = payload.get("kg_depth", 0)
        chunks.append(payload)

    return chunks


# ── Nivel 2 — BM25 ───────────────────────────────────────────────────────────

def aplicar_bm25(query: str, chunks: list[dict]) -> list[dict]:
    """Calcula score BM25 para cada chunk y lo normaliza a [0, 1]."""
    if not chunks:
        return chunks

    tokenize = lambda t: t.lower().split()
    corpus = [tokenize(c.get("texto", "")) for c in chunks]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(tokenize(query))

    max_score = max(scores) if max(scores) > 0 else 1.0
    for i, chunk in enumerate(chunks):
        chunk["_score_bm25"] = float(scores[i]) / max_score

    return chunks


# ── Nivel 5 — Reranking Híbrido ──────────────────────────────────────────────

def reranking_hibrido(chunks: list[dict], top_k_final: int = 3) -> list[dict]:
    """
    Puntuación = (0.4 × SimCoseno) + (0.4 × BM25_norm) + (0.2 × KG_norm)
    KG_norm = 1 / (profundidad + 1) ∈ [0, 1]
    """
    w_cos = CFG_RANK["weight_cosine"]
    w_bm25 = CFG_RANK["weight_bm25"]
    w_kg = CFG_RANK["weight_kg"]

    for chunk in chunks:
        cos = chunk.get("_score_coseno", 0.0)
        bm25 = chunk.get("_score_bm25", 0.0)
        depth = chunk.get("_kg_depth", 0)
        kg_norm = 1.0 / (depth + 1)

        chunk["_score_final"] = (w_cos * cos) + (w_bm25 * bm25) + (w_kg * kg_norm)

    chunks.sort(key=lambda c: c["_score_final"], reverse=True)
    return chunks[:top_k_final]


# ── Construcción del bloque CONTEXTO_RECUPERADO ───────────────────────────────

def construir_contexto(chunks: list[dict]) -> str:
    """
    Genera el bloque de contexto estructurado para entregar a Gemma 4.
    Incluye jerarquía normativa al inicio (pirámide de Kelsen).
    """
    if not chunks:
        return "CONTEXTO_RECUPERADO: Sin resultados relevantes."

    bloques = []

    # ── Encabezado: jerarquía normativa ──────────────────────────────────────
    niveles = sorted(
        set(c.get("nivel_normativo", "Ley") for c in chunks),
        key=lambda n: {"Constitución": 0, "Ley": 1, "Reglamento": 2}.get(n, 3)
    )
    jerarquia = " > ".join(f"[{n}]" for n in niveles)
    bloques.append(f"JERARQUÍA NORMATIVA: {jerarquia}\n")

    # ── Chunks ────────────────────────────────────────────────────────────────
    for i, chunk in enumerate(chunks, 1):
        bloque = f"""--- FUENTE {i} ---
DOCUMENTO:    {chunk.get('nombre', '')}
NOMENCLATURA: {chunk.get('nomenclatura', '')}
ESTADO:       {chunk.get('estado', '').upper()}
ARTÍCULO:     {chunk.get('articulo', '')}
METADATA:     materia={chunk.get('materia', '')} | vigencia={chunk.get('vigencia', '')} | nivel={chunk.get('nivel_normativo', '')}
RELACIONES:   {chunk.get('relaciones', 'N/A')}
FUENTE:       corpus/{chunk.get('estado', '')}/{chunk.get('nomenclatura', '')}/{chunk.get('nomenclatura', '')}_art{str(chunk.get('articulo', '')).zfill(3)}.json

TEXTO:
{chunk.get('texto', '')}
"""
        bloques.append(bloque)

    return "\nCONTEXTO_RECUPERADO:\n\n" + "\n".join(bloques)


# ── Pipeline completo ─────────────────────────────────────────────────────────

def generar_contexto(
    query: str,
    estado: Optional[str] = None,
    nomenclatura: Optional[str] = None,
    materia: Optional[str] = None
) -> tuple[str, list[dict]]:
    """
    Pipeline completo de recuperación:
    Vectorial → BM25 → Reranking → Construcción de contexto

    Returns:
        (bloque_contexto: str, chunks_seleccionados: list[dict])
    """
    top_k = CFG.get("retrieval", {}).get("top_k_retrieval", 20)
    top_k_final = CFG.get("retrieval", {}).get("top_k_final", 3)

    # Nivel 1: Vector search con filtros
    chunks = buscar_vectorial(query, estado, nomenclatura, materia, top_k)

    if not chunks:
        return "CONTEXTO_RECUPERADO: Sin resultados relevantes.", []

    # Nivel 2: BM25
    chunks = aplicar_bm25(query, chunks)

    # Nivel 5: Reranking híbrido
    chunks = reranking_hibrido(chunks, top_k_final)

    # Construcción de contexto estructurado
    contexto = construir_contexto(chunks)

    return contexto, chunks
