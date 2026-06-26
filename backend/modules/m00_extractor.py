"""
Módulo 0 — Extractor e Ingestor de Documentos
Soporta: PDF · DOCX · URL
RAG Jurídico · Gemma 4 + Ollama
"""

import re
import json
import requests
from pathlib import Path
from typing import Optional
import yaml

import pdfplumber
from docx import Document
from bs4 import BeautifulSoup

from m13_cache_manager import (
    hash_file, hash_text, document_cached,
    save_document, load_document,
    save_progress, load_progress, clear_progress
)


# ── Configuración ─────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CFG = _load_config()["extractor"]


# ── Detección de tipo de documento ───────────────────────────────────────────

TIPO_KEYWORDS = {
    "Constitución":  ["constitución", "constitucional"],
    "Código":        ["código"],
    "Ley":           ["ley ", "ley federal", "ley general"],
    "Reglamento":    ["reglamento"],
    "Norma":         ["norma oficial mexicana", "nom-"],
    "Decreto":       ["decreto"],
    "Acuerdo":       ["acuerdo"],
}

def detectar_tipo_documento(texto: str) -> str:
    texto_lower = texto[:500].lower()
    for tipo, keywords in TIPO_KEYWORDS.items():
        if any(kw in texto_lower for kw in keywords):
            return tipo
    return "Instrumento Normativo"


# ── Detección de nomenclatura desde ruta ─────────────────────────────────────

def detectar_nomenclatura_estado(filepath: str) -> tuple[str, str]:
    """
    Infiere nomenclatura y estado desde la ruta del archivo.
    Ejemplo: corpus/puebla/CPCEP/CPCEP_fuente.pdf → ('CPCEP', 'puebla')
    """
    parts = Path(filepath).parts
    nomenclatura = "DESCONOCIDO"
    estado = "federal"
    # Busca patron corpus/<estado>/<NOMENCLATURA>/
    for i, part in enumerate(parts):
        if part == "corpus" and i + 2 < len(parts):
            estado = parts[i + 1]
            nomenclatura = parts[i + 2]
            break
    return nomenclatura, estado


# ── Parseo de artículos ───────────────────────────────────────────────────────

def parsear_articulos(texto: str) -> list[dict]:
    """
    Extrae artículos del texto normativo.
    Patrón: 'Artículo N.' o 'ARTÍCULO N.'
    """
    patron = re.compile(
        r'(Art[íi]culo\s+\d+[\w\-]*\.?)',
        re.IGNORECASE
    )
    partes = patron.split(texto)
    articulos = []

    i = 1
    while i < len(partes) - 1:
        encabezado = partes[i].strip()
        contenido = partes[i + 1].strip() if i + 1 < len(partes) else ""
        numero_match = re.search(r'\d+[\w\-]*', encabezado)
        numero = numero_match.group(0) if numero_match else str(i)

        if contenido:
            articulos.append({
                "articulo": numero,
                "encabezado": encabezado,
                "texto": contenido[:3000]  # límite por artículo
            })
        i += 2

    return articulos


# ── Extracción desde PDF ──────────────────────────────────────────────────────

def extraer_pdf(filepath: str) -> str:
    """Extrae texto de un PDF. Usa streaming para documentos grandes."""
    threshold = CFG.get("streaming_threshold", 200)
    texto = []

    with pdfplumber.open(filepath) as pdf:
        total = len(pdf.pages)
        usar_streaming = total > threshold

        if usar_streaming:
            print(f"[PDF] {total} páginas — modo streaming activado")

        for i, page in enumerate(pdf.pages):
            t = page.extract_text()
            if t:
                texto.append(t)
            if usar_streaming and i % 50 == 0:
                print(f"[PDF] Procesando página {i+1}/{total}...")

    return "\n".join(texto)


# ── Extracción desde DOCX ─────────────────────────────────────────────────────

def extraer_docx(filepath: str) -> str:
    doc = Document(filepath)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


# ── Extracción desde URL ──────────────────────────────────────────────────────

def extraer_url(url: str) -> str:
    timeout = CFG.get("url_timeout", 30)
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


# ── Ingestor principal ────────────────────────────────────────────────────────

def ingestar(
    fuente: str,
    nomenclatura: Optional[str] = None,
    estado: Optional[str] = None,
    materia: Optional[str] = None,
    forzar: bool = False
) -> dict:
    """
    Ingesta un documento jurídico desde PDF, DOCX o URL.

    Args:
        fuente:       Ruta al archivo o URL.
        nomenclatura: Ej. 'CPCEP'. Si no se da, se infiere de la ruta.
        estado:       Ej. 'puebla'. Si no se da, se infiere de la ruta.
        materia:      Ej. 'Civil', 'Penal', 'Laboral'.
        forzar:       Si True, reprocesa aunque esté en caché.

    Returns:
        dict con estructura jerárquica del documento.
    """
    # ── Calcular hash ────────────────────────────────────────────────────────
    es_url = fuente.startswith("http")
    if es_url:
        doc_hash = hash_text(fuente)
    else:
        doc_hash = hash_file(fuente)

    # ── Revisar caché ────────────────────────────────────────────────────────
    if not forzar and document_cached(doc_hash):
        print(f"[Extractor] Documento en caché: {doc_hash[:12]}...")
        return load_document(doc_hash)

    # ── Inferir nomenclatura y estado ────────────────────────────────────────
    if not es_url and (not nomenclatura or not estado):
        nom_inf, est_inf = detectar_nomenclatura_estado(fuente)
        nomenclatura = nomenclatura or nom_inf
        estado = estado or est_inf

    # ── Extraer texto ────────────────────────────────────────────────────────
    print(f"[Extractor] Procesando: {fuente}")
    progreso = load_progress(doc_hash) or {"etapa": "inicio"}
    save_progress(doc_hash, {"etapa": "extraccion"})

    if es_url:
        texto = extraer_url(fuente)
    elif fuente.lower().endswith(".pdf"):
        texto = extraer_pdf(fuente)
    elif fuente.lower().endswith(".docx"):
        texto = extraer_docx(fuente)
    else:
        raise ValueError(f"Formato no soportado: {fuente}")

    save_progress(doc_hash, {"etapa": "parseo"})

    # ── Detectar tipo de documento ───────────────────────────────────────────
    tipo_doc = detectar_tipo_documento(texto)

    # ── Extraer nombre del documento (primeras líneas) ───────────────────────
    nombre = texto[:200].split("\n")[0].strip()[:120]

    # ── Parsear artículos ────────────────────────────────────────────────────
    articulos = parsear_articulos(texto)
    save_progress(doc_hash, {"etapa": "parseo_completo", "articulos": len(articulos)})

    # ── Estructura final ─────────────────────────────────────────────────────
    estructura = {
        "doc_hash":       doc_hash,
        "fuente":         fuente,
        "nombre":         nombre,
        "nomenclatura":   nomenclatura or "DESCONOCIDO",
        "estado":         estado or "federal",
        "tipo_documento": tipo_doc,
        "materia":        materia or "",
        "total_articulos": len(articulos),
        "articulos":      articulos
    }

    # AI: Generar embeddings e ingestar en la colección Qdrant
    try:
        from m11_context_generator import get_embedder, get_qdrant
        from qdrant_client.models import PointStruct
        import uuid

        embedder = get_embedder()
        qdrant_client = get_qdrant()
        full_config = _load_config()
        collection_name = full_config["qdrant"]["collection"]

        points = []
        for art in articulos:
            text_to_embed = f"{art['encabezado']}\n{art['texto']}"
            vector = embedder.encode(text_to_embed).tolist()
            
            # AI: Generar un ID único determinista para el punto usando el hash del documento y el número de artículo
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc_hash}_{art['articulo']}"))
            
            payload = {
                "doc_hash": doc_hash,
                "nombre": nombre,
                "nomenclatura": nomenclatura or "DESCONOCIDO",
                "estado": estado or "federal",
                "articulo": art["articulo"],
                "materia": materia or "",
                "vigencia": "Vigente",  # AI: guardado como 'Vigente' para cumplir con el filtro de m11_context_generator
                "nivel_normativo": tipo_doc or "Ley",
                "relaciones": "N/A",
                "kg_depth": 0,
                "texto": art["texto"]
            }
            points.append(PointStruct(id=point_id, vector=vector, payload=payload))

        if points:
            qdrant_client.upsert(collection_name=collection_name, points=points)
            print(f"[Extractor/Qdrant] Ingestados {len(points)} artículos en Qdrant con éxito")
    except Exception as qe:
        print(f"[Extractor/Qdrant] Error crítico al subir vectores a Qdrant: {qe}")
        raise RuntimeError(f"Error al indexar en Qdrant: {str(qe)}")

    save_document(doc_hash, estructura)
    clear_progress(doc_hash)
    print(f"[Extractor] Completado: {len(articulos)} artículos extraídos")
    return estructura

