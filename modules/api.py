"""
API REST — RAG Jurídico
FastAPI · Gemma 4 + Ollama
Compatible con n8n, web, agentes autónomos
"""

from pathlib import Path
from typing import Optional
import yaml
import uvicorn
import uuid

from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import stripe

from m00_extractor import ingestar
from m11_context_generator import generar_contexto
from m12_ollama_adapter import generar_respuesta
from payments import (
    obtener_planes, actualizar_precio_plan, guardar_sesion, obtener_sesion,
    eliminar_sesion, verificar_seguridad_cloudflare, crear_stripe_checkout,
    registrar_cliente_pagado, verificar_pago_cliente, llamar_ollama_redaccion,
    enviar_correo_institucional
)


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


# AI: Nuevos modelos para gestión de pagos y redacción
class SeleccionPlanRequest(BaseModel):
    plan_id: str


class StripeCheckoutRequest(BaseModel):
    session_id: str


class FormularioClienteRequest(BaseModel):
    session_id: str
    nombre: str
    email: str
    datos: dict


class ActualizarPrecioRequest(BaseModel):
    precio: float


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


# ── Endpoints de Pagos y Formulario (Puntos 1-8 y 9) ──────────────────────────

@app.get("/planes", tags=["Pagos"])
def listar_planes():
    """Retorna los 6 planes de la plataforma con sus precios actuales (editables)."""
    return obtener_planes()


@app.put("/planes/{plan_id}", tags=["Pagos"])
def modificar_precio_plan(plan_id: str, req: ActualizarPrecioRequest):
    """Permite modificar el precio de cualquier plan en caliente (editable no fijo)."""
    exito = actualizar_precio_plan(plan_id, req.precio)
    if not exito:
        raise HTTPException(status_code=404, detail="Plan no encontrado o inválido.")
    return {"status": "ok", "message": f"Precio de {plan_id} actualizado a {req.precio}"}


@app.post("/pago/seleccionar", tags=["Pagos"])
def seleccionar_plan(req: SeleccionPlanRequest):
    """
    1. Recibe la selección de un plan de los 6 disponibles.
    2. Crea una sesión temporal y la guarda en el servidor.
    """
    planes = obtener_planes()
    if req.plan_id not in planes:
        raise HTTPException(status_code=400, detail="Plan inválido.")
    
    session_id = str(uuid.uuid4())
    datos_sesion = {
        "session_id": session_id,
        "plan_id": req.plan_id,
        "intentos_pago": 0,
        "estado": "seleccionado",
        "datos_cliente": {}
    }
    guardar_sesion(session_id, datos_sesion)
    return {"session_id": session_id, "plan": planes[req.plan_id]}


@app.post("/pago/stripe-checkout", tags=["Pagos"])
def checkout_stripe(req: StripeCheckoutRequest, request: Request):
    """
    3. Verifica que pase la seguridad de Cloudflare.
    4. Inicia Stripe Checkout redirigiendo a la pasarela de Stripe.
    """
    # Validar seguridad de Cloudflare
    verificar_seguridad_cloudflare(request)
    
    sesion = obtener_sesion(req.session_id)
    if not sesion:
        raise HTTPException(status_code=404, detail="Sesión no encontrada o expirada.")
    
    url_checkout = crear_stripe_checkout(sesion["plan_id"], req.session_id)
    return {"url": url_checkout}


@app.get("/pago/exito", tags=["Pagos"])
def pago_exitoso(session_id: str, session_local: str):
    """
    Stripe redirecciona aquí tras un pago exitoso.
    5. Registra al cliente verificado y redirige a la siguiente ventana.
    """
    sesion = obtener_sesion(session_local)
    if not sesion:
        raise HTTPException(status_code=404, detail="Sesión local no encontrada.")
    
    # AI: Verificar el pago contra Stripe
    try:
        session_stripe = stripe.checkout.Session.retrieve(session_id)
        if session_stripe.payment_status == "paid":
            sesion["estado"] = "pagado"
            guardar_sesion(session_local, sesion)
            
            # Registrar cliente
            email_cliente = session_stripe.customer_details.email if session_stripe.customer_details else "pagado@ejemplo.com"
            registrar_cliente_pagado(session_local, email_cliente, sesion["plan_id"])
            
            # Redirigir a la siguiente ventana de nuestra web (simulada)
            return RedirectResponse(url=f"/docs#/Pagos/formulario_cliente?session_id={session_local}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error validando pago con Stripe: {str(e)}")
    
    raise HTTPException(status_code=400, detail="El pago no ha sido completado.")


@app.get("/pago/cancelado", tags=["Pagos"])
def pago_cancelado(session_local: str):
    """
    Stripe redirecciona aquí si el pago falla o se cancela.
    7. Al tener 7 oportunidades de pago rechazadas, borra los temporales y vuelve al inicio.
    """
    sesion = obtener_sesion(session_local)
    if not sesion:
        return RedirectResponse(url="/")
    
    sesion["intentos_pago"] += 1
    if sesion["intentos_pago"] >= 7:
        eliminar_sesion(session_local)
        print(f"[Pagos] Sesión {session_local} eliminada tras 7 intentos fallidos.")
        return RedirectResponse(url="/")
    
    guardar_sesion(session_local, sesion)
    raise HTTPException(status_code=402, detail=f"Pago rechazado. Intento {sesion['intentos_pago']}/7.")


@app.post("/registro-cliente", tags=["Clientes"])
def registro_cliente(req: FormularioClienteRequest):
    """
    5. Recibe el formulario con los datos seguros del cliente.
    Invoca a la IA local en Docker (Gemma 3) para redactar y envía el correo institucional.
    """
    # Verificar que el cliente haya pagado
    if not verificar_pago_cliente(req.session_id):
        raise HTTPException(status_code=403, detail="No se ha detectado el pago para esta sesión.")
    
    # Generar borrador usando Ollama local (Gemma 3)
    try:
        redaccion = llamar_ollama_redaccion(req.nombre, req.datos)
        
        # Enviar por correo institucional
        asunto = f"Borrador de Documento Requerido — {req.nombre}"
        cuerpo = (
            f"Estimado/a {req.nombre},\n\n"
            f"Adjuntamos la redacción de sus archivos requeridos generada por nuestra IA:\n\n"
            f"{redaccion}\n\n"
            f"Atentamente,\n"
            f"Equipo Legal RAG"
        )
        enviar_correo_institucional(req.email, asunto, cuerpo)
        
        # Actualizar la sesión
        sesion = obtener_sesion(req.session_id)
        if sesion:
            sesion["estado"] = "completado"
            sesion["datos_cliente"] = {"nombre": req.nombre, "email": req.email, "datos": req.datos}
            guardar_sesion(req.session_id, sesion)
            
        return {
            "status": "success",
            "message": "Formulario procesado. Documento redactado y enviado al correo institucional.",
            "redaccion": redaccion
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en procesamiento/envío: {str(e)}")


# ── Punto de entrada ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host=CFG["api"]["host"],
        port=CFG["api"]["port"],
        reload=CFG["api"]["reload"]
    )
