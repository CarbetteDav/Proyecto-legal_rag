# Pruebas · RAG Jurídico

Este directorio contiene las pruebas automatizadas del sistema organizadas por niveles.

## Estructura de Pruebas

```
tests/
├── unit/           # Pruebas unitarias (funciones aisladas)
│   └── test_payments.py
├── integration/    # Pruebas de integración (FastAPI + Qdrant + Ollama)
│   └── test_api_endpoints.py
├── e2e/            # Pruebas End-to-End (flujos completos)
└── README.md
```

## Ejecución de Pruebas

Para ejecutar las pruebas del backend, asegúrate de estar dentro del entorno virtual correspondiente y ejecuta `pytest`:

```bash
# Ejecutar todas las pruebas
pytest

# Ejecutar solo pruebas unitarias
pytest tests/unit/
```
