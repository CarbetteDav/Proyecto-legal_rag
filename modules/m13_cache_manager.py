"""
Módulo 13 — Gestor de Estado y Caché
RAG Jurídico · Gemma 4 + Ollama
"""

import os
import json
import hashlib
import shutil
from pathlib import Path
from typing import Optional
import numpy as np
import yaml


# ── Carga de configuración ────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CFG = _load_config()
BASE = Path(CFG["cache"]["base_path"].replace("~", str(Path.home())))


# ── Estructura de directorios ─────────────────────────────────────────────────

def init_cache() -> None:
    """Crea la estructura de directorios de caché si no existe."""
    for sub in ["documents", "chunks", "embeddings", "graph", "progress"]:
        (BASE / sub).mkdir(parents=True, exist_ok=True)


# ── Hash de documento ─────────────────────────────────────────────────────────

def hash_file(filepath: str) -> str:
    """Calcula SHA-256 de un archivo."""
    sha = hashlib.sha256()
    with open(filepath, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            sha.update(block)
    return sha.hexdigest()


def hash_text(text: str) -> str:
    """Calcula SHA-256 de un string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── Documentos ────────────────────────────────────────────────────────────────

def save_document(doc_hash: str, structure: dict) -> None:
    path = BASE / "documents" / f"{doc_hash}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(structure, f, ensure_ascii=False, indent=2)


def load_document(doc_hash: str) -> Optional[dict]:
    path = BASE / "documents" / f"{doc_hash}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def document_cached(doc_hash: str) -> bool:
    return (BASE / "documents" / f"{doc_hash}.json").exists()


# ── Chunks ────────────────────────────────────────────────────────────────────

def save_chunk(chunk_hash: str, chunk: dict) -> None:
    path = BASE / "chunks" / f"{chunk_hash}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chunk, f, ensure_ascii=False, indent=2)


def load_chunk(chunk_hash: str) -> Optional[dict]:
    path = BASE / "chunks" / f"{chunk_hash}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def chunk_cached(chunk_hash: str) -> bool:
    return (BASE / "chunks" / f"{chunk_hash}.json").exists()


# ── Embeddings ────────────────────────────────────────────────────────────────

def save_embedding(chunk_hash: str, layer: int, vector: np.ndarray) -> None:
    path = BASE / "embeddings" / f"{chunk_hash}_capa{layer}.npy"
    np.save(str(path), vector)


def load_embedding(chunk_hash: str, layer: int) -> Optional[np.ndarray]:
    path = BASE / "embeddings" / f"{chunk_hash}_capa{layer}.npy"
    if not path.exists():
        return None
    return np.load(str(path))


def embedding_cached(chunk_hash: str, layer: int) -> bool:
    return (BASE / "embeddings" / f"{chunk_hash}_capa{layer}.npy").exists()


# ── Knowledge Graph ───────────────────────────────────────────────────────────

def save_graph(doc_hash: str, graph: dict) -> None:
    path = BASE / "graph" / f"{doc_hash}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)


def load_graph(doc_hash: str) -> Optional[dict]:
    path = BASE / "graph" / f"{doc_hash}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ── Progreso de ingesta ───────────────────────────────────────────────────────

def save_progress(doc_hash: str, state: dict) -> None:
    """Guarda el estado actual de ingesta (artículo o página procesada)."""
    path = BASE / "progress" / f"{doc_hash}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_progress(doc_hash: str) -> Optional[dict]:
    path = BASE / "progress" / f"{doc_hash}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def clear_progress(doc_hash: str) -> None:
    path = BASE / "progress" / f"{doc_hash}.json"
    if path.exists():
        path.unlink()


# ── Política LRU (limpieza por tamaño) ───────────────────────────────────────

def cache_size_gb() -> float:
    """Calcula el tamaño total de la caché en GB."""
    total = sum(f.stat().st_size for f in BASE.rglob("*") if f.is_file())
    return total / (1024 ** 3)


def enforce_lru() -> None:
    """Elimina archivos más antiguos si se supera el límite configurado."""
    limit_gb = CFG["cache"]["max_size_gb"]
    if cache_size_gb() <= limit_gb:
        return

    files = sorted(
        [f for f in BASE.rglob("*") if f.is_file()],
        key=lambda f: f.stat().st_atime
    )
    for f in files:
        if cache_size_gb() <= limit_gb * 0.9:
            break
        f.unlink()
        print(f"[Caché LRU] Eliminado: {f.name}")


# ── Init automático ───────────────────────────────────────────────────────────

init_cache()
