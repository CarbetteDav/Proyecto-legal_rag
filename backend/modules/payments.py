"""
Módulo de Pagos, Seguridad y Envío de Correo — RAG Jurídico
Stripe + Cloudflare + Ollama local + SMTP
"""

import os
import json
import smtplib
import uuid
import yaml
from pathlib import Path
from typing import Optional, Dict, Any
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from fastapi import Request, HTTPException
import stripe

# ── Configuración ─────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def _save_config(config: dict) -> None:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)

CFG = _load_config()
stripe.api_key = os.getenv("STRIPE_API_KEY", CFG.get("stripe", {}).get("api_key", "sk_test_placeholder"))

# Rutas de almacenamiento local
BASE_CACHE = Path(CFG["cache"]["base_path"].replace("~", str(Path.home())))
SESSIONS_DIR = BASE_CACHE / "sessions"
REGISTRY_FILE = BASE_CACHE / "registro_pagos.json"

# Asegurar directorios
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
if not REGISTRY_FILE.exists():
    with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump({}, f, indent=2)


# ── 1. Gestión de Planes y Precios ───────────────────────────────────────────

def obtener_planes() -> Dict[str, Any]:
    """Retorna los planes configurados en settings.yaml."""
    cfg = _load_config()
    return cfg.get("planes", {})

def actualizar_precio_plan(plan_id: str, nuevo_precio: float) -> bool:
    """Modifica el precio de un plan en settings.yaml (haciéndolo editable)."""
    cfg = _load_config()
    if "planes" not in cfg or plan_id not in cfg["planes"]:
        return False
    cfg["planes"][plan_id]["precio"] = nuevo_precio
    _save_config(cfg)
    return True


# ── 2. Control de Sesiones Temporales ─────────────────────────────────────────

def obtener_ruta_sesion(session_id: str) -> Path:
    return SESSIONS_DIR / f"session_{session_id}.json"

def guardar_sesion(session_id: str, datos: Dict[str, Any]) -> None:
    path = obtener_ruta_sesion(session_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)

def obtener_sesion(session_id: str) -> Optional[Dict[str, Any]]:
    path = obtener_ruta_sesion(session_id)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def eliminar_sesion(session_id: str) -> None:
    path = obtener_ruta_sesion(session_id)
    if path.exists():
        path.unlink()


# ── 3. Enlace y Seguridad con Cloudflare ──────────────────────────────────────

def verificar_seguridad_cloudflare(request: Request) -> Dict[str, str]:
    """
    Verifica que las peticiones pasen por la seguridad de Cloudflare.
    Valida la presencia de headers de Cloudflare (CF-Connecting-IP y CF-RAY).
    """
    cfg = _load_config()
    require_cf = cfg.get("cloudflare", {}).get("require_cf_headers", False)

    cf_ip = request.headers.get("cf-connecting-ip")
    cf_ray = request.headers.get("cf-ray")

    if require_cf and (not cf_ip or not cf_ray):
        raise HTTPException(
            status_code=403,
            detail="Acceso denegado: La petición debe pasar obligatoriamente por Cloudflare."
        )

    return {
        "client_ip": cf_ip or request.client.host if request.client else "unknown",
        "cf_ray": cf_ray or "none"
    }


# ── 4. Integración con Stripe Checkout ─────────────────────────────────────────

def crear_stripe_checkout(plan_id: str, session_id: str) -> str:
    """
    Crea una sesión de Stripe Checkout dinámica usando el precio editable del plan.
    """
    planes = obtener_planes()
    if plan_id not in planes:
        raise HTTPException(status_code=400, detail="Plan seleccionado inválido.")

    plan = planes[plan_id]
    cfg = _load_config()
    stripe_cfg = cfg.get("stripe", {})

    # AI: Se crea la sesión de Stripe Checkout usando price_data dinámico para evitar precios fijos
    try:
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'mxn',
                    'product_data': {
                        'name': plan['nombre'],
                        'description': f"Suscripción al {plan['nombre']}",
                    },
                    'unit_amount': int(plan['precio'] * 100),  # Stripe requiere centavos
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=stripe_cfg["success_url_template"].replace("{CHECKOUT_SESSION_ID}", "{CHECKOUT_SESSION_ID}") + f"&session_local={session_id}",
            cancel_url=stripe_cfg["cancel_url_template"].replace("{CHECKOUT_SESSION_ID}", "{CHECKOUT_SESSION_ID}") + f"&session_local={session_id}",
        )
        return session.url
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al crear sesión de pago en Stripe: {str(e)}")


# ── 5. Registro de Clientes Pagados ───────────────────────────────────────────

def registrar_cliente_pagado(session_id: str, email: str, plan_id: str) -> None:
    """Registra de manera permanente al cliente que completó el pago."""
    try:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            registro = json.load(f)
    except Exception:
        registro = {}

    registro[session_id] = {
        "email": email,
        "plan_id": plan_id,
        "pagado": True,
        "timestamp": str(uuid.uuid4()) # ID de registro único
    }

    with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=2)

def verificar_pago_cliente(session_id: str) -> bool:
    """Verifica si el cliente correspondiente a la sesión ha pagado."""
    try:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            registro = json.load(f)
        return session_id in registro
    except Exception:
        return False


# ── 6. Redacción mediante IA Local y Envío por Correo ──────────────────────────

def llamar_ollama_redaccion(nombre: str, datos: Dict[str, Any]) -> str:
    """Llama a la IA local (Gemma 3) para redactar los archivos requeridos del cliente."""
    cfg = _load_config()
    ollama_cfg = cfg.get("ollama", {})
    url = f"{ollama_cfg.get('base_url', 'http://localhost:11434')}/api/generate"

    # Prompt estructurado para la redacción
    prompt = (
        f"<start_of_turn>user\n"
        f"Eres un redactor jurídico especializado. Redacta de forma profesional, clara y "
        f"formal el documento legal o archivo requerido para el cliente con los siguientes datos:\n\n"
        f"Nombre del cliente: {nombre}\n"
        f"Datos del Formulario:\n{json.dumps(datos, ensure_ascii=False, indent=2)}\n\n"
        f"Redacta únicamente el documento, sin comentarios adicionales ni introducciones informales.\n"
        f"<end_of_turn>\n"
        f"<start_of_turn>model\n"
    )

    payload = {
        "model": ollama_cfg.get("model", "gemma3"),
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,
            "num_ctx": ollama_cfg.get("num_ctx", 8192)
        }
    }

    try:
        import requests
        r = requests.post(url, json=payload, timeout=90)
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        raise RuntimeError(f"Error al conectar con la IA local de Ollama: {str(e)}")

def enviar_correo_institucional(destinatario: str, asunto: str, cuerpo: str) -> None:
    """Envía el correo al cliente utilizando SMTP institucional."""
    cfg = _load_config()
    email_cfg = cfg.get("email", {})

    host = email_cfg.get("smtp_host")
    port = email_cfg.get("smtp_port", 587)
    user = email_cfg.get("smtp_user")
    pwd = email_cfg.get("smtp_password")
    from_addr = email_cfg.get("from_email")

    if not host or not user or not pwd:
        # AI: Si no está configurado el SMTP, simulamos el envío de forma segura para no interrumpir el flujo en desarrollo
        print(f"[SMTP Simulado] Enviando correo a {destinatario} con asunto: {asunto}")
        return

    msg = MIMEMultipart()
    msg['From'] = from_addr
    msg['To'] = destinatario
    msg['Subject'] = asunto
    msg.attach(MIMEText(cuerpo, 'plain', 'utf-8'))

    try:
        server = smtplib.SMTP(host, port)
        server.starttls()
        server.login(user, pwd)
        server.sendmail(from_addr, [destinatario], msg.as_string())
        server.quit()
        print(f"[SMTP] Correo enviado con éxito a {destinatario}")
    except Exception as e:
        raise RuntimeError(f"Error al enviar el correo SMTP: {str(e)}")
