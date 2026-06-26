# Frontend · RAG Jurídico

Este directorio contiene el frontend de la aplicación web RAG Jurídico. Es una aplicación web moderna implementada con JavaScript Vanilla, HTML5 semántico y CSS3 personalizado.

## Estructura de Carpetas

```
frontend/
├── public/                 # Archivos estáticos servidos directamente
│   ├── index.html          # Landing page principal y consola de pruebas
│   ├── success.html        # Redirección de Stripe en pago exitoso
│   ├── cancel.html         # Redirección de Stripe en pago cancelado
│   └── assets/             # Fuentes, imágenes o íconos locales
├── src/                    # Lógica y estilos modularizados
│   ├── components/         # Componentes dinámicos de UI
│   │   └── chatbot.js      # Interfaz de chat interactiva
│   ├── services/           # Interacción con APIs externas
│   │   └── api.js          # Cliente de API para conectar con FastAPI
│   └── styles/             # Hojas de estilo
│       └── global.css      # Sistema de diseño central, colores y layouts
└── README.md               # Este archivo
```

## Características de Diseño
1. **Glassmorphism**: Fondo con desenfoque de cristal (`backdrop-filter`) y bordes semi-transparentes para una interfaz limpia y elegante.
2. **Tema Oscuro Dinámico**: Colores oscuros seleccionados (HSL) y acentos púrpura/azules modernos.
3. **Micro-animaciones**: Transiciones suaves al interactuar con botones, tarjetas y chat.
4. **Integración con Stripe**: Permite seleccionar y comprar planes de Stripe en la sección de precios a través del checkout oficial.
