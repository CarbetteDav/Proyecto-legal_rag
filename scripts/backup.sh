#!/bin/bash
# ============================================================
#  RAG Jurídico — Script de Respaldo (Backup)
#  Copia de seguridad del almacenamiento de Qdrant y Sesiones
# ============================================================

set -e

BACKUP_DIR="./backups/$(date +%Y-%m-%d_%H-%M-%S)"
mkdir -p "$BACKUP_DIR"

echo "=============================================="
echo "  RAG Jurídico — Respaldando Datos..."
echo "=============================================="

# 1. Respaldar Qdrant Storage si corre localmente
if [ -d "infra/qdrant_storage" ]; then
    echo "[1/2] Copiando base de datos Qdrant..."
    cp -r infra/qdrant_storage "$BACKUP_DIR/qdrant_storage"
    echo "      ✓ Qdrant db copiada"
else
    echo "[1/2] Advertencia: No se encontró la carpeta infra/qdrant_storage para respaldar."
fi

# 2. Respaldar configuración settings.yaml y registro de pagos
echo "[2/2] Respaldando archivos de configuración..."
if [ -f "backend/config/settings.yaml" ]; then
    cp backend/config/settings.yaml "$BACKUP_DIR/settings.yaml"
    echo "      ✓ settings.yaml copiado"
fi

# Crear archivo tar comprimido
tar -czf "${BACKUP_DIR}.tar.gz" -C "$BACKUP_DIR" .
rm -rf "$BACKUP_DIR"

echo "=============================================="
echo "  Respaldo completado con éxito: ${BACKUP_DIR}.tar.gz"
echo "=============================================="
