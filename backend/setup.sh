#!/bin/bash
# ============================================================
#  RAG Jurídico — Setup Inicial
#  MacBook Air M5 · Gemma 4 + Ollama + Qdrant
#  Ejecutar desde la raíz del proyecto: bash setup.sh
# ============================================================

set -e

echo ""
echo "=============================================="
echo "  RAG Jurídico — Setup"
echo "=============================================="
echo ""

# ── 1. Estructura de carpetas ─────────────────────────────────────────────────
echo "[1/5] Creando estructura de carpetas..."

mkdir -p corpus/federal
mkdir -p corpus/puebla
mkdir -p corpus/cdmx
mkdir -p corpus/jalisco
mkdir -p modules
mkdir -p config
mkdir -p docs/arquitectura

echo "      ✓ corpus/ organizado por estado"

# ── 2. Python ────────────────────────────────────────────────────────────────
echo ""
echo "[2/5] Instalando dependencias Python..."
pip install -r requirements.txt --quiet
echo "      ✓ Dependencias instaladas"

# ── 3. Ollama ────────────────────────────────────────────────────────────────
echo ""
echo "[3/5] Verificando Ollama..."

if ! command -v ollama &> /dev/null; then
    echo "      ✗ Ollama no encontrado."
    echo "        Instala desde: https://ollama.com"
    echo "        Luego ejecuta: ollama pull gemma3"
    exit 1
fi

# Verificar si el modelo está disponible
if ollama list | grep -q "gemma3"; then
    echo "      ✓ Modelo gemma3 disponible"
else
    echo "      Descargando gemma3 (puede tardar varios minutos)..."
    ollama pull gemma3
    echo "      ✓ gemma3 descargado"
fi

# ── 4. Qdrant ────────────────────────────────────────────────────────────────
echo ""
echo "[4/5] Verificando Qdrant..."

if ! command -v docker &> /dev/null; then
    echo "      ✗ Docker no encontrado."
    echo "        Instala Docker Desktop para Mac y vuelve a ejecutar."
    echo ""
    echo "        Alternativa sin Docker:"
    echo "        pip install qdrant-client[local]"
    echo "        (cambia qdrant_client a modo local en settings.yaml)"
    exit 1
fi

# Verificar si ya corre
if docker ps | grep -q "qdrant"; then
    echo "      ✓ Qdrant ya está corriendo"
else
    echo "      Iniciando Qdrant..."
    docker run -d \
        --name qdrant_legal \
        -p 6333:6333 \
        -v "$(pwd)/qdrant_storage:/qdrant/storage" \
        qdrant/qdrant:latest
    echo "      ✓ Qdrant iniciado en localhost:6333"
fi

# ── 5. Colección Qdrant ───────────────────────────────────────────────────────
echo ""
echo "[5/5] Inicializando colección Qdrant..."

python3 - << 'PYEOF'
import time, sys
time.sleep(2)  # esperar que Qdrant arranque
try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PayloadSchemaType

    client = QdrantClient(host="localhost", port=6333)
    collections = [c.name for c in client.get_collections().collections]

    if "legal_rag" not in collections:
        client.create_collection(
            collection_name="legal_rag",
            vectors_config=VectorParams(size=768, distance=Distance.COSINE)
        )
        # Payload Index para filtros O(1)
        for field in ["materia", "vigencia", "autoridad", "estado", "nomenclatura"]:
            client.create_payload_index(
                collection_name="legal_rag",
                field_name=field,
                field_schema=PayloadSchemaType.KEYWORD
            )
        print("      ✓ Colección 'legal_rag' creada con índices de payload")
    else:
        print("      ✓ Colección 'legal_rag' ya existe")
except Exception as e:
    print(f"      ✗ Error Qdrant: {e}")
    sys.exit(1)
PYEOF

# ── Resumen ───────────────────────────────────────────────────────────────────
echo ""
echo "=============================================="
echo "  Setup completado"
echo "=============================================="
echo ""
echo "  Para iniciar el sistema:"
echo ""
echo "  Terminal 1:  ollama serve"
echo "  Terminal 2:  cd modules && python api.py"
echo ""
echo "  API disponible en:  http://localhost:8000"
echo "  Docs interactivos:  http://localhost:8000/docs"
echo ""
echo "  Ejemplo de ingesta:"
echo "  curl -X POST http://localhost:8000/ingestar \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"fuente\": \"corpus/puebla/CPCEP/CPCEP_fuente.pdf\"}'"
echo ""
echo "  Ejemplo de consulta:"
echo "  curl -X POST http://localhost:8000/consulta \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"pregunta\": \"¿Cuáles son los plazos para contestar una demanda?\", \"estado\": \"puebla\", \"nomenclatura\": \"CPCEP\"}'"
echo ""
