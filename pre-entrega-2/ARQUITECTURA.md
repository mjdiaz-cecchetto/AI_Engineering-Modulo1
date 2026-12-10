# Arquitectura y guía de archivos — `pre-entrega-2`

Este documento explica qué hace cada carpeta y cada archivo del proyecto, cómo se conectan entre sí y cómo extenderlo de forma ordenada.

---

## Flujo general de una consulta

```text
Navegador (frontend/)
   │  POST /api/chat o /api/chat/stream
   ▼
Capa Web (app/api/server.py)
   │  Valida entrada y arma SolicitudLLM (app/core/schemas.py)
   │  Lee configuración del .env (app/core/config.py)
   ▼
Capa de Servicios (app/services/factory.py)
   │  crear_cliente() elige el proveedor y lo envuelve en ClienteConReintentos
   ▼
Capa de Clientes (app/clients/)
   │  ClienteOpenAI / ClienteAnthropic / ClienteMock
   ▼
Respuesta normal (JSON) o en tiempo real (SSE Streaming) hacia el navegador
```

---

## Archivos en la raíz (`pre-entrega-2/`)

| Archivo | Qué hace |
| :--- | :--- |
| **`run_server.py`** | Punto de entrada para levantar la aplicación web (`python run_server.py`). Llama a `run_server()` de `app/api/server.py` en `http://127.0.0.1:8000`. |
| **`main.py`** | Punto de entrada por consola (`python main.py`). Hace una prueba rápida preguntando *"¿Qué es la entropía?"* en modo normal y en modo streaming. |
| **`requirements.txt`** | Lista de dependencias de Python necesarias para ejecutar el proyecto (`openai`, `anthropic`, `pydantic`, `python-dotenv`, etc.). |
| **`.env`** | Archivo local (privado, ignorado por Git) con tus variables de entorno y API keys reales. |
| **`.env.example`** | Plantilla de ejemplo que muestra qué variables configurar en `.env` sin exponer claves. |
| **`.gitignore`** | Indica a Git qué archivos y carpetas no subir al repositorio (`.env`, `.venv/`, `__pycache__/`, `*.pyc`). |
| **`README.md`** | Guía rápida de instalación y ejecución del proyecto. |
| **`ARQUITECTURA.md`** | Este archivo: documentación detallada de cada carpeta y módulo. |

---

## Carpeta `app/` (Backend en Python)

Contiene toda la lógica del servidor y la integración con los LLMs, dividida por capas de responsabilidad.

- **`app/__init__.py`**: Marca a `app/` como un paquete de Python para permitir importaciones limpias (`from app.core...`, `from app.clients...`).

### 1. `app/core/` — Dominio y configuración base
No depende de ningún proveedor de IA ni del servidor HTTP. Es el núcleo del proyecto.

- **`app/core/__init__.py`**: Re-exporta los modelos, excepciones y funciones de configuración para facilitar las importaciones.
- **`app/core/schemas.py`**: Define los modelos **Pydantic** (`Mensaje`, `SolicitudLLM`, `UsoTokens`, `RespuestaLLM`) y la jerarquía de excepciones del dominio (`ErrorLLM`, `ErrorConfiguracionLLM`, `ErrorAutenticacionLLM`, `ErrorTransitorioLLM`).
- **`app/core/config.py`**: Carga las variables desde `.env` con `python-dotenv` y las valida con el modelo `Configuracion` (proveedor activo, API keys, modelos por defecto y parámetros de reintentos).

### 2. `app/clients/` — Integraciones con proveedores de LLM
Cada proveedor vive en su propio archivo implementando el mismo contrato.

- **`app/clients/__init__.py`**: Exporta `ClienteLLM`, `ClienteMock`, `ClienteOpenAI` y `ClienteAnthropic`.
- **`app/clients/base.py`**: Define la clase abstracta `ClienteLLM` con los dos métodos obligatorios que todo proveedor debe implementar: `generar()` (respuesta completa) y `generar_stream()` (streaming de fragmentos).
- **`app/clients/openai.py`**: Implementación asíncrona para OpenAI (`AsyncOpenAI`). Adapta mensajes, `system`, `temperature` y `max_completion_tokens`, y traduce los errores del SDK de OpenAI a excepciones del dominio.
- **`app/clients/anthropic.py`**: Implementación asíncrona para Anthropic/Claude (`AsyncAnthropic`). Extrae mensajes `system` al parámetro dedicado de Claude, maneja respuestas de texto y streaming, y traduce errores del SDK de Anthropic.
- **`app/clients/mock.py`**: Cliente simulado local. Responde sin conexión a internet ni consumo de API, ideal para pruebas y desarrollo.

### 3. `app/services/` — Orquestación y resiliencia
Agrupa lógica transversal que envuelve o coordina a los clientes.

- **`app/services/__init__.py`**: Exporta `ClienteConReintentos` y `crear_cliente`.
- **`app/services/factory.py`**:
  - **`ClienteConReintentos`** (patrón *Decorator*): Envuelve cualquier `ClienteLLM` y reintenta automáticamente con backoff exponencial solo ante `ErrorTransitorioLLM`. En streaming, evita reintentar si ya se emitieron fragmentos.
  - **`crear_cliente()`** (patrón *Factory*): Lee la configuración, instancia el cliente correspondiente (`mock`, `openai` o `anthropic`) y lo devuelve envuelto con reintentos.

### 4. `app/api/` — Capa HTTP / Servidor Web
Conecta el backend de Python con la interfaz web del navegador.

- **`app/api/__init__.py`**: Exporta `run_server`.
- **`app/api/server.py`**: Servidor HTTP multihilo (`ThreadingHTTPServer`) sin dependencias externas.
  - Sirve los archivos estáticos de `frontend/` (`/` → `index.html`, `styles.css`, `app.js`).
  - `GET /api/config`: Devuelve el proveedor y modelo activos (sin exponer API keys).
  - `POST /api/chat`: Recibe `messages` (historial multi-turno), `system`, `temperature`, `max_tokens` y adjuntos opcionales; devuelve JSON con la respuesta y tokens usados.
  - `POST /api/chat/stream`: Igual que `/api/chat`, pero transmite los fragmentos en tiempo real usando Server-Sent Events (SSE).
  - Mapea las excepciones del dominio a códigos HTTP claros (`400`, `401`, `422`, `502`, `503`).

---

## Carpeta `frontend/` (Interfaz Web)

Interfaz visual pantalla completa dividida en **25% controles/pregunta** y **75% conversación**.

- **`frontend/index.html`**: Estructura HTML de la aplicación: cabecera con estado del servidor, selector de proveedor y modo (Streaming/Normal), panel colapsable de configuración avanzada (System Prompt, Temperatura y Max tokens), cuadro de pregunta con adjunto de archivos, panel de carga, banner de errores y feed de conversación.
- **`frontend/styles.css`**: Diseño visual oscuro (*glassmorphism*), layout 25%/75% responsive, estilos de Markdown (títulos, listas, citas, bloques de código), scrollbars personalizados y animaciones (`shimmer`, *typing dots*, barra de progreso, cursor de streaming y *shake* de error).
- **`frontend/app.js`**: Lógica del navegador en JavaScript puro:
  - Consulta `/api/config`, `/api/chat` y `/api/chat/stream` (con soporte para cancelar generación usando `AbortController`).
  - Mantiene el historial multi-turno en memoria y en `sessionStorage`.
  - Renderiza **Markdown seguro** (escapando HTML contra XSS) en tiempo real durante el streaming, con botones de copiar por mensaje y por bloque de código.
  - Gestiona la configuración avanzada, los presets de System Prompt y la carga de archivos por botón o *Drag & Drop*.

---

## Cómo escalar el proyecto

- **Agregar un nuevo proveedor (ej. Gemini u Ollama):** Crear `app/clients/gemini.py` heredando de `ClienteLLM`, exportarlo en `app/clients/__init__.py` y registrarlo en `app/services/factory.py`.
- **Agregar nuevos servicios (ej. RAG, métricas de costo, comparador):** Crear módulos nuevos dentro de `app/services/`.
- **Migrar el servidor a FastAPI:** Reemplazar únicamente `app/api/server.py` sin tocar `core/`, `clients/`, `services/` ni `frontend/`.
- **Agregar tests automatizados:** Crear una carpeta `tests/` en la raíz probando `app.core`, `app.services` y `app.api` usando `ClienteMock`.
