# RAG Jurídico · Gemma 4 + Ollama

Sistema local de consulta de legislación mexicana.  
**MacBook Air M5 · 16 GB RAM · Sin dependencias de nube.**

---

## Instalación desde cero

```bash
# 1. Clona o descarga la carpeta del proyecto
cd legal_rag

# 2. Ejecuta el setup automático (instala todo)
bash setup.sh
```

El script instala dependencias Python, descarga el modelo Gemma 4,  
levanta Qdrant en Docker y crea la colección con índices.

---

## Estructura del proyecto

```
legal_rag/
├── corpus/
│   ├── federal/
│   │   └── CPEUM/
│   │       └── CPEUM_fuente.pdf
│   ├── puebla/
│   │   ├── CPCEP/
│   │   │   └── CPCEP_fuente.pdf
│   │   └── CPEP/
│   │       └── CPEP_fuente.pdf
│   └── <estado>/
│       └── <NOMENCLATURA>/
│           └── <NOMENCLATURA>_fuente.pdf
│
├── modules/
│   ├── m00_extractor.py        ← Extrae PDF/DOCX/URL
│   ├── m11_context_generator.py ← RAG: Vector+BM25+Reranking
│   ├── m12_ollama_adapter.py   ← Prompt Gemma 4 + Guardrails
│   ├── m13_cache_manager.py    ← Caché en disco
│   └── api.py                  ← API REST (FastAPI)
│
├── config/
│   └── settings.yaml           ← Configuración central
│
├── docs/
│   └── arquitectura/
│       └── legal_rag_gemma4_ollama.md
│
├── requirements.txt
├── setup.sh
└── README.md
```

---

## Uso diario

### 1. Iniciar servicios

```bash
# Terminal 1: Modelo local
ollama serve

# Terminal 2: API
cd modules
python api.py
```

API disponible en: `http://localhost:8000`  
Documentación interactiva: `http://localhost:8000/docs`

---

### 2. Agregar una ley nueva

Coloca el PDF en la carpeta correcta:

```
corpus/puebla/CPCEP/CPCEP_fuente.pdf
```

Luego ingestala:

```bash
curl -X POST http://localhost:8000/ingestar \
  -H "Content-Type: application/json" \
  -d '{
    "fuente": "corpus/puebla/CPCEP/CPCEP_fuente.pdf"
  }'
```

El sistema detecta automáticamente nomenclatura y estado desde la ruta.

---

### 3. Hacer una consulta

```bash
curl -X POST http://localhost:8000/consulta \
  -H "Content-Type: application/json" \
  -d '{
    "pregunta": "¿Cuáles son los plazos para contestar una demanda civil?",
    "estado": "puebla",
    "nomenclatura": "CPCEP",
    "modo": "corto"
  }'
```

**Respuesta:**

```json
{
  "pregunta": "¿Cuáles son los plazos para contestar una demanda civil?",
  "respuesta": "Según el CPCEP, Artículo 272...",
  "citas": ["Artículo 272"],
  "valido": true,
  "advertencia": null,
  "chunks_usados": 3
}
```

---

### 4. Listar corpus disponible

```bash
curl http://localhost:8000/corpus
```

---

## Nomenclatura de estados y leyes

| Estado | Carpeta | Ejemplo de ley |
|--------|---------|----------------|
| Federal | `federal/` | `CPEUM`, `CCF`, `LFT` |
| Puebla | `puebla/` | `CPCEP`, `CPEP`, `CCP` |
| CDMX | `cdmx/` | `CPCCDMX`, `CPCDMX` |
| Jalisco | `jalisco/` | `CPCJ`, `CPJ` |

**Regla:** estado en minúsculas, nomenclatura en MAYÚSCULAS.

---

## Integración con n8n

1. Nodo: **HTTP Request**
2. Método: `POST`
3. URL: `http://localhost:8000/consulta`
4. Body (JSON):

```json
{
  "pregunta": "{{ $json.pregunta }}",
  "estado": "puebla",
  "nomenclatura": "CPCEP"
}
```

5. La respuesta llega en `$.respuesta` con citas verificadas.

---

## Modos de consulta

| Modo | `num_predict` | Uso recomendado |
|------|---------------|-----------------|
| `corto` | 512 tokens | Consultas directas, artículos específicos |
| `largo` | 2048 tokens | Análisis complejos, comparaciones |

---

## Solución de problemas

| Problema | Solución |
|----------|----------|
| `Connection refused :11434` | Ejecuta `ollama serve` en otra terminal |
| `Connection refused :6333` | Ejecuta `docker start qdrant_legal` |
| Respuesta vacía | Verifica que el corpus esté ingestado |
| Citas no verificadas | El guardrail actúa automáticamente; revisa el corpus |
