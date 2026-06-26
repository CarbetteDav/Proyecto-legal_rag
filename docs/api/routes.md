# Rutas de la API (API Reference)

El backend de **RAG Jurídico** se expone a través de una API REST implementada con FastAPI en el puerto `8000`.

---

## 1. Sistema & Estado

### `GET /`
Retorna información general del sistema, como el título, descripción y versión de la API.

### `GET /health`
Verifica la disponibilidad de los servicios clave:
- Conexión con Ollama local.
- Conexión con Qdrant Vector DB.

---

## 2. Ingesta & Corpus

### `POST /ingestar`
Sube y procesa un archivo PDF legal para indexarlo en Qdrant.
- **Request Body**:
  ```json
  {
    "fuente": "corpus/puebla/CPCEP/CPCEP_fuente.pdf"
  }
  ```
- **Response**:
  ```json
  {
    "status": "ok",
    "mensaje": "Ingesta completada exitosamente.",
    "documento": "CPCEP",
    "estado": "puebla",
    "chunks": 42
  }
  ```

### `GET /corpus`
Lista todos los documentos legales indexados en el sistema organizados por nomenclatura y estado.

---

## 3. Consulta RAG

### `POST /consulta`
Realiza una consulta de lenguaje natural contra el corpus de leyes de un estado y nomenclatura específicos.
- **Request Body**:
  ```json
  {
    "pregunta": "¿Cuáles son los plazos para contestar una demanda?",
    "estado": "puebla",
    "nomenclatura": "CPCEP",
    "modo": "corto"
  }
  ```
- **Response**:
  ```json
  {
    "pregunta": "¿Cuáles son los plazos para contestar una demanda?",
    "respuesta": "De conformidad con el artículo 272 del CPCEP, el plazo para contestar la demanda es de nueve días...",
    "citas": ["Artículo 272"],
    "valido": true,
    "advertencia": null,
    "chunks_usados": 3
  }
  ```

---

## 4. Pagos (Stripe)

### `GET /planes`
Obtiene los planes de Stripe configurados en el archivo `settings.yaml`.

### `PUT /planes/{plan_id}`
Actualiza el precio de un plan de forma dinámica en la configuración de la API.

### `POST /pago/seleccionar`
Selecciona un plan y genera una sesión local.
- **Request Body**:
  ```json
  {
    "plan_id": "plan3"
  }
  ```

### `POST /pago/stripe-checkout`
Crea e inicia una sesión en la pasarela de Stripe Checkout para el plan seleccionado.
- **Request Body**:
  ```json
  {
    "session_id": "session-uuid-local"
  }
  ```

### `GET /pago/exito`
Callback de éxito al que Stripe redirige al cliente tras confirmar el pago.

### `GET /pago/cancelado`
Callback de cancelación al que Stripe redirige en caso de error o cancelación.
