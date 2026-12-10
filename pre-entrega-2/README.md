# pre-entrega-2 — Unified Async LLM Client + Web Frontend

Cliente asíncrono unificado (**OpenAI**, **Anthropic** y **mock**) con arquitectura modular escalable e interfaz web pantalla completa con soporte para **streaming**, **Markdown**, **historial multi-turno**, **configuración avanzada** y **adjunto de archivos**.

## Arquitectura del proyecto

```text
pre-entrega-2/
├── app/
│   ├── core/
│   │   ├── config.py        # Lectura y validación del archivo .env
│   │   └── schemas.py       # Modelos Pydantic y excepciones del dominio
│   ├── clients/
│   │   ├── base.py          # Contrato abstracto ClienteLLM
│   │   ├── mock.py          # Cliente simulado (sin API key ni costos)
│   │   ├── openai.py        # Cliente asíncrono para OpenAI
│   │   └── anthropic.py     # Cliente asíncrono para Anthropic (Claude)
│   ├── services/
│   │   └── factory.py       # Fábrica de clientes + reintentos con backoff
│   └── api/
│       └── server.py        # Servidor HTTP local (/api/config, /api/chat, /api/chat/stream)
├── frontend/
│   ├── index.html           # Interfaz web 25% controles / 75% conversación
│   ├── styles.css           # Estilos pantalla completa y animaciones
│   └── app.js               # Markdown en vivo, historial multi-turno y archivos
├── run_server.py            # Punto de entrada para la interfaz web
├── main.py                  # Punto de entrada CLI ("¿Qué es la entropía?")
├── requirements.txt         # Dependencias del proyecto
├── .env.example             # Plantilla de variables de entorno
├── .gitignore
└── README.md
```

### Por qué esta estructura escala bien
- **`app/core/`**: Dominio puro (esquemas, errores y configuración), sin depender de ningún proveedor ni capa HTTP.
- **`app/clients/`**: Cada proveedor vive aislado; agregar Gemini u Ollama es solo sumar un archivo nuevo en `clients/` y registrarlo en `services/factory.py`.
- **`app/services/`**: Lógica transversal (reintentos, fábrica, futuros servicios como RAG o métricas).
- **`app/api/`**: Capa de transporte HTTP separada; se puede migrar a FastAPI sin tocar `core/`, `clients/` ni `services/`.

## Requisitos

- Python 3.12+

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Cómo correrlo

### Interfaz Web (Frontend + Backend)

```powershell
python run_server.py
```

*(También podés ejecutarlo como módulo: `python -m app.api.server`.)*

Luego abrí en tu navegador: **http://127.0.0.1:8000**

### Consola (CLI)

```powershell
python main.py
```
