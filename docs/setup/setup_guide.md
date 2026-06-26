# Guía de Instalación y Setup (Setup Guide)

Sigue estos pasos para instalar y ejecutar **RAG Jurídico** en tu entorno local.

## Requisitos Previos

- **macOS** (MacBook Air/Pro con procesadores Apple Silicon M1-M5 recomendado).
- **Python 3.10+**.
- **Docker Desktop** (para levantar Qdrant).
- **Ollama** instalado y corriendo localmente (https://ollama.com).

---

## Paso 1: Levantar Qdrant

Asegúrate de que Docker Desktop esté en ejecución y ejecuta la base de datos vectorial Qdrant:

```bash
docker run -d \
  --name qdrant_legal \
  -p 6333:6333 \
  -v "$(pwd)/qdrant_storage:/qdrant/storage" \
  qdrant/qdrant:latest
```

---

## Paso 2: Descargar Modelo Local

Inicia el servicio de Ollama y descarga el modelo Gemma:

```bash
ollama pull gemma3
```

---

## Paso 3: Configurar Variables de Entorno

Copia la plantilla de variables de entorno y agrega tu API Key de Stripe si deseas probar la pasarela de pagos:

```bash
cp infra/.env.example infra/.env
```

---

## Paso 4: Iniciar el Backend FastAPI

Instala las dependencias y corre la API:

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn modules.api:app --reload
```

---

## Paso 5: Abrir el Frontend

Abre el archivo `frontend/public/index.html` directamente en tu navegador o sírvelo usando un servidor local:

```bash
cd frontend/public
python3 -m http.server 3000
```

Accede desde `http://localhost:3000` en tu navegador.
