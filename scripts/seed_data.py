#!/usr/bin/env python3
"""
Script de Carga de Datos Semilla (Seed Data)
Indexa PDFs legislativos de prueba en la base de datos vectorial Qdrant.
"""

import os
import sys
import requests

API_URL = "http://localhost:8000"

# Leyes de ejemplo a ingestar
LEYES_SEMILLA = [
    "backend/corpus/federal/CPEUM/CPEUM_fuente.pdf",
    "backend/corpus/puebla/CPCEP/CPCEP_fuente.pdf"
]

def seed():
    print("Iniciando carga de leyes semilla...")
    
    # Verificar si el backend está activo
    try:
        res = requests.get(f"{API_URL}/health")
        if res.status_code != 200:
            print("El servicio de API no está saludable o no responde correctamente.")
            sys.exit(1)
    except requests.exceptions.ConnectionError:
        print(f"No se pudo conectar a la API en {API_URL}. Inicia el backend primero.")
        sys.exit(1)
        
    for ley in LEYES_SEMILLA:
        if not os.path.exists(ley):
            print(f"Ignorando {ley} (el archivo no existe físicamente en el disco).")
            continue
            
        print(f"Ingestando {ley}...")
        try:
            response = requests.post(f"{API_URL}/ingestar", json={"fuente": ley})
            if response.status_code == 200:
                print(f"✓ Éxito: {response.json().get('mensaje')}")
            else:
                print(f"✗ Fallo: {response.text}")
        except Exception as e:
            print(f"✗ Error: {e}")

if __name__ == "__main__":
    seed()
