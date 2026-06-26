# RAG Jurídico · Gemma 3 + Ollama + Stripe + Cloudflare

Sistema local y seguro de consulta de legislación mexicana.  
**MacBook Air/Pro · 16 GB RAM · Sin dependencias de nube.**

---

## Nueva Estructura del Proyecto

El proyecto está organizado según estándares arquitectónicos modernos para separar responsabilidades de manera limpia:

```
legal_rag/
├── backend/                 # Capa de lógica y API (FastAPI)
│   ├── config/              # Configuración (settings.yaml)
│   ├── modules/             # Procesamiento (api.py, extractor, ollama, payments)
│   ├── corpus/              # Leyes locales y federales en PDF
│   ├── requirements.txt     # Dependencias de Python
│   └── setup.sh             # Inicializador automático del backend
│
├── frontend/                # Interfaz de usuario (Landing Page + Consola RAG)
│   ├── public/              # Archivos HTML estáticos e integración Stripe
│   └── src/                 # Lógica (JS, CSS y componentes modulares)
│
├── infra/                   # Orquestación de infraestructura (DevOps)
│   ├── docker/              # Dockerfiles de construcción
│   └── docker-compose.yml   # Configuración de Docker para Qdrant y API
│
├── docs/                    # Documentación del proyecto
│   ├── api/                 # Referencia de rutas FastAPI
│   ├── setup/               # Guía de instalación y configuración
│   └── architecture/        # Guía de arquitectura del sistema
│
├── scripts/                 # Scripts de utilidad
│   ├── seed_data.py         # Carga de datos semilla de prueba
│   └── backup.sh            # Copias de seguridad de datos vectoriales
│
└── tests/                   # Suite de pruebas automatizadas
    ├── unit/                # Pruebas unitarias
    └── integration/         # Pruebas de integración
```

---

## Guía de Inicio Rápido

Para una explicación completa del despliegue y configuración, consulta la [Guía de Setup](docs/setup/setup_guide.md).

### 1. Iniciar Base de Datos Vectorial (Qdrant)
```bash
docker run -d \
  --name qdrant_legal \
  -p 6333:6333 \
  -v "$(pwd)/infra/qdrant_storage:/qdrant/storage" \
  qdrant/qdrant:latest
```

### 2. Iniciar el Backend FastAPI
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn modules.api:app --reload
```

### 3. Servir el Frontend
```bash
cd frontend/public
python3 -m http.server 3000
```
Abre tu navegador en `http://localhost:3000`.

---

## Documentación Completa

- [Arquitectura del Sistema](docs/architecture/architecture_guide.md)
- [Referencia de Rutas de la API](docs/api/routes.md)
- [Instalación desde Cero](docs/setup/setup_guide.md)
