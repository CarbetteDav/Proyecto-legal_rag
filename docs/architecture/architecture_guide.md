# Guía de Arquitectura · RAG Jurídico

Este documento detalla la arquitectura de software de **RAG Jurídico**, un sistema local de consulta de legislación mexicana que garantiza privacidad y alto rendimiento.

## Diagrama de Bloques

```mermaid
graph TD
    subgraph Frontend [Capa de Presentación]
        UI[Landing Page / HTML5]
        Chat[Chatbot Component / Vanilla JS]
        API_Client[API Client / services/api.js]
    end

    subgraph Backend [Capa de Lógica / FastAPI]
        API[api.py FastAPI Router]
        Extractor[m00_extractor.py]
        Context[m11_context_generator.py]
        Ollama[m12_ollama_adapter.py]
        Cache[m13_cache_manager.py]
        Payments[payments.py / Stripe]
    end

    subgraph Almacenamiento
        Qdrant[Qdrant Vector DB / Docker]
        Disk[Caché & Registro Local de Clientes]
    end

    UI --> Chat
    Chat --> API_Client
    API_Client -->|Peticiones HTTP| API
    API --> Extractor
    API --> Context
    API --> Ollama
    API --> Payments
    Context --> Qdrant
    Extractor --> Qdrant
    Payments -->|Stripe Checkout| Disk
