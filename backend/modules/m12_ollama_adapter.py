"""
Módulo 12 — Adaptador Ollama
Plantilla Gemma 4 · Control de Context Window · Guardrails Jurídicos
RAG Jurídico · Gemma 4 + Ollama
"""

import re
import json
import requests
from pathlib import Path
from typing import Optional, Generator
import yaml


# ── Configuración ─────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CFG = _load_config()["ollama"]

SYSTEM_PROMPT = """Eres un asistente jurídico especializado en derecho mexicano.

Responde únicamente utilizando el contexto proporcionado.

Si el contexto es insuficiente indica exactamente:
"No existe información suficiente en la base jurídica para responder con certeza."

Debes citar siempre:
- Documento (nomenclatura)
- Artículo
- Fracción (si aplica)
- Inciso (si aplica)

No inventes normas.
No inventes jurisprudencia.
No inventes reformas."""


# ── Estimación de tokens (aproximación: 4 chars ≈ 1 token) ───────────────────

def estimar_tokens(texto: str) -> int:
    return len(texto) // 4


# ── Truncar contexto si excede la ventana ─────────────────────────────────────

def truncar_contexto(contexto: str, num_ctx: int, reserva: int) -> str:
    limite = (num_ctx - reserva) * 4  # en caracteres
    if len(contexto) > limite:
        print(f"[Adaptador] Contexto truncado de {len(contexto)} a {limite} chars")
        return contexto[:limite] + "\n[CONTEXTO TRUNCADO POR LÍMITE DE VENTANA]"
    return contexto


# ── Construcción del prompt con tokens de control Gemma 4 ────────────────────

def construir_prompt(consulta: str, contexto: str, num_predict: int = None) -> dict:
    """
    Envuelve el prompt con los tokens de control de Gemma 4.
    Ollama no aplica la plantilla por defecto con prompts en crudo.
    """
    num_ctx = CFG["num_ctx"]
    reserva = CFG.get("context_reserve_tokens", 512)

    contexto_safe = truncar_contexto(contexto, num_ctx, reserva)

    prompt_text = (
        f"<start_of_turn>user\n"
        f"{SYSTEM_PROMPT}\n\n"
        f"{contexto_safe}\n\n"
        f"CONSULTA:\n{consulta}\n"
        f"<end_of_turn>\n"
        f"<start_of_turn>model\n"
    )

    payload = {
        "model":  CFG["model"],
        "prompt": prompt_text,
        "stream": False,
        "options": {
            "temperature":    CFG["temperature"],
            "top_p":          CFG["top_p"],
            "repeat_penalty": CFG["repeat_penalty"],
            "num_ctx":        num_ctx,
            "num_predict":    num_predict or CFG["num_predict_short"],
            "stop":           CFG["stop_tokens"]
        }
    }

    return payload


# ── Guardrail: Validación de citas ────────────────────────────────────────────

def extraer_citas(texto: str) -> list[str]:
    """Extrae todas las citas de artículos y fracciones de una respuesta."""
    patron_art = re.findall(r'Art[íi]culo\s+\d+[\w\-]*', texto, re.IGNORECASE)
    patron_frac = re.findall(r'Fracci[oó]n\s+[A-Za-z0-9]+', texto, re.IGNORECASE)
    return patron_art + patron_frac


def validar_citas(respuesta: str, contexto: str) -> tuple[bool, list[str]]:
    """
    Verifica que todas las citas en la respuesta existan en el contexto.
    Returns: (valido: bool, citas_invalidas: list[str])
    """
    citas = extraer_citas(respuesta)
    invalidas = []
    for cita in citas:
        # Normalizar para comparación flexible
        cita_norm = re.sub(r'\s+', ' ', cita.lower().strip())
        contexto_norm = contexto.lower()
        if cita_norm not in contexto_norm:
            invalidas.append(cita)
    return len(invalidas) == 0, invalidas


# ── Llamada a Ollama ──────────────────────────────────────────────────────────

def llamar_ollama(payload: dict) -> str:
    url = f"{CFG['base_url']}/api/generate"
    try:
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        return data.get("response", "").strip()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "No se puede conectar a Ollama. "
            "Ejecuta: ollama serve"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama tardó demasiado. Reduce el contexto o num_predict.")


# ── Pipeline de generación con guardrails ─────────────────────────────────────

def generar_respuesta(
    consulta: str,
    contexto: str,
    modo: str = "corto"        # "corto" | "largo"
) -> dict:
    """
    Genera una respuesta jurídica verificada.

    Args:
        consulta: Pregunta del usuario.
        contexto: Bloque CONTEXTO_RECUPERADO del Módulo 11.
        modo:     'corto' (512 tokens) o 'largo' (2048 tokens).

    Returns:
        dict con 'respuesta', 'citas', 'valido', y 'advertencia' si aplica.
    """
    num_predict = (
        CFG["num_predict_long"] if modo == "largo"
        else CFG["num_predict_short"]
    )

    # ── Intento 1: temperature normal ─────────────────────────────────────────
    payload = construir_prompt(consulta, contexto, num_predict)
    respuesta = llamar_ollama(payload)

    valido, invalidas = validar_citas(respuesta, contexto)

    if valido:
        return {
            "respuesta": respuesta,
            "citas": extraer_citas(respuesta),
            "valido": True,
            "advertencia": None
        }

    # ── Intento 2: temperature 0.0 (modo determinista) ────────────────────────
    print(f"[Guardrail] Citas no verificadas: {invalidas}. Reintentando con temperature 0.0...")
    payload["options"]["temperature"] = 0.0
    respuesta2 = llamar_ollama(payload)

    valido2, invalidas2 = validar_citas(respuesta2, contexto)

    if valido2:
        return {
            "respuesta": respuesta2,
            "citas": extraer_citas(respuesta2),
            "valido": True,
            "advertencia": "Respuesta generada en modo determinista por inconsistencia de citas."
        }

    # ── Fallo definitivo: guardrail activo ────────────────────────────────────
    print(f"[Guardrail] Citas aún inválidas: {invalidas2}. Activando guardrail.")
    return {
        "respuesta": (
            "No puedo verificar las citas en la fuente proporcionada. "
            "Por favor reformule la consulta o amplíe el corpus jurídico disponible."
        ),
        "citas": [],
        "valido": False,
        "advertencia": f"Citas no encontradas en contexto: {invalidas2}"
    }
