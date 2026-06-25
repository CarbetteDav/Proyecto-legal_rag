"""
API REST — RAG Jurídico
FastAPI · Gemma 4 + Ollama
Compatible con n8n, web, agentes autónomos
"""

from pathlib import Path
from typing import Optional
import yaml
import uvicorn

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from m00_extractor import ingestar
from m11_context_generator import generar_contexto
from m12_ollama_adapter import generar_respuesta


# ── Configuración ─────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CFG = _load_config()


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="RAG Jurídico",
    description="Sistema RAG para consulta de legislación mexicana con Gemma 4 + Ollama",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # Ajustar en producción
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Modelos de request/response ───────────────────────────────────────────────

class ConsultaRequest(BaseModel):
    pregunta: str
    estado: Optional[str] = None         # ej. "puebla", "federal"
    nomenclatura: Optional[str] = None   # ej. "CPCEP", "CPEUM"
    materia: Optional[str] = None        # ej. "Civil", "Penal"
    modo: Optional[str] = "corto"        # "corto" | "largo"


class ConsultaResponse(BaseModel):
    pregunta: str
    respuesta: str
    citas: list[str]
    valido: bool
    advertencia: Optional[str]
    chunks_usados: int


class IngestaRequest(BaseModel):
    fuente: str                          # ruta o URL
    nomenclatura: Optional[str] = None
    estado: Optional[str] = None
    materia: Optional[str] = None
    forzar: bool = False


class IngestaResponse(BaseModel):
    doc_hash: str
    nombre: str
    nomenclatura: str
    estado: str
    tipo_documento: str
    total_articulos: int


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/", tags=["Sistema"])
def raiz():
    return {
        "sistema": "RAG Jurídico",
        "modelo": CFG["ollama"]["model"],
        "estado": "activo"
    }


@app.get("/health", tags=["Sistema"])
def health():
    """Verifica que la API esté activa. Usado por n8n para health check."""
    return {"status": "ok"}


@app.post("/consulta", response_model=ConsultaResponse, tags=["Consulta"])
def consulta(req: ConsultaRequest):
    """
    Consulta jurídica con RAG.

    Flujo:
    1. Recupera chunks relevantes (Vector + BM25 + Reranking)
    2. Construye contexto estructurado
    3. Genera respuesta con Gemma 4
    4. Valida citas (guardrail)

    Compatible con n8n HTTP Request node.
    """
    if not req.pregunta.strip():
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")

    try:
        # Módulo 11: Recuperación de contexto
        contexto, chunks = generar_contexto(
            query=req.pregunta,
            estado=req.estado,
            nomenclatura=req.nomenclatura,
            materia=req.materia
        )

        # Módulo 12: Generación con guardrails
        resultado = generar_respuesta(
            consulta=req.pregunta,
            contexto=contexto,
            modo=req.modo or "corto"
        )

        return ConsultaResponse(
            pregunta=req.pregunta,
            respuesta=resultado["respuesta"],
            citas=resultado["citas"],
            valido=resultado["valido"],
            advertencia=resultado["advertencia"],
            chunks_usados=len(chunks)
        )

    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error interno: {str(e)}")


@app.post("/ingestar", response_model=IngestaResponse, tags=["Ingesta"])
def ingestar_documento(req: IngestaRequest, background_tasks: BackgroundTasks):
    """
    Ingesta un documento jurídico (PDF, DOCX o URL).
    Extrae, estructura y guarda en caché.
    """
    try:
        estructura = ingestar(
            fuente=req.fuente,
            nomenclatura=req.nomenclatura,
            estado=req.estado,
            materia=req.materia,
            forzar=req.forzar
        )
        return IngestaResponse(
            doc_hash=estructura["doc_hash"],
            nombre=estructura["nombre"],
            nomenclatura=estructura["nomenclatura"],
            estado=estructura["estado"],
            tipo_documento=estructura["tipo_documento"],
            total_articulos=estructura["total_articulos"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en ingesta: {str(e)}")


@app.get("/corpus", tags=["Corpus"])
def listar_corpus():
    """Lista todos los documentos disponibles organizados por estado y nomenclatura."""
    corpus_path = Path(__file__).parent.parent / "corpus"
    resultado = {}

    if not corpus_path.exists():
        return {"corpus": {}}

    for estado_dir in sorted(corpus_path.iterdir()):
        if not estado_dir.is_dir():
            continue
        estado = estado_dir.name
        resultado[estado] = []
        for nom_dir in sorted(estado_dir.iterdir()):
            if nom_dir.is_dir():
                archivos = list(nom_dir.glob("*_fuente.*"))
                resultado[estado].append({
                    "nomenclatura": nom_dir.name,
                    "archivos": [a.name for a in archivos]
                })

    return {"corpus": resultado}


# ── Punto de entrada ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host=CFG["api"]["host"],
        port=CFG["api"]["port"],
        reload=CFG["api"]["reload"]
    )
