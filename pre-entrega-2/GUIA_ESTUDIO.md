# Guía de Estudio — `pre-entrega-2`

Esta guía está pensada para entender **desde lo más básico hasta lo más avanzado** cómo funciona tu propio proyecto, paso a paso, leyendo los archivos reales de `pre-entrega-2`.

---

## Nivel 1 — Fundamentos de Python aplicados al proyecto

### 1. Variables de entorno y archivo `.env`
- **Archivo para leer:** `app/core/config.py` y `.env.example`
- **Conceptos clave:**
  - **¿Qué es una variable de entorno?** Es un dato de configuración (como una API key) que vive fuera del código fuente.
  - **¿Por qué no poner claves en el código?** Porque si subís tu código a GitHub, cualquiera podría robar tu API key y gastar tu saldo. Por eso `.env` está en `.gitignore` y solo subimos `.env.example` vacío.
  - **`load_dotenv(...)`**: Lee el archivo `.env` y carga esas variables en memoria para que `os.getenv("ANTHROPIC_API_KEY")` pueda leerlas.

### 2. Modelos de datos con Pydantic y Excepciones propias
- **Archivo para leer:** `app/core/schemas.py`
- **Conceptos clave:**
  - **`BaseModel` (Pydantic):** Define la "forma exacta" que deben tener los datos (`Mensaje`, `SolicitudLLM`, `UsoTokens`, `RespuestaLLM`). Si alguien pasa `max_tokens=-5` o un `role` inválido, Pydantic frena el error automáticamente antes de llamar a la API.
  - **`Field(...)`:** Agrega reglas de validación (`min_length=1`, `gt=0`, `le=8192`).
  - **Herencia de excepciones:** Creamos una clase base `ErrorLLM(Exception)` y subclases específicas:
    - `ErrorConfiguracionLLM`: falta una clave o `.env` está mal.
    - `ErrorAutenticacionLLM`: API key inválida (`401`). **No tiene sentido reintentar.**
    - `ErrorTransitorioLLM`: corte de red, timeout o rate limit (`429`/`5xx`). **Sí tiene sentido reintentar.**

### 3. Programación asíncrona (`async` / `await`) y Streaming (`yield`)
- **Archivo para leer:** `app/clients/mock.py` y `main.py`
- **Conceptos clave:**
  - **`async def` y `await`:** Consultar un LLM por internet tarda varios segundos. Con `async/await`, Python no bloquea todo el programa mientras espera la respuesta de la red.
  - **`asyncio.run(main())`:** Arranca el *event loop* que ejecuta el código asíncrono.
  - **`yield` y `AsyncIterator[str]`:** En `generar()` esperamos toda la respuesta y hacemos `return`. En `generar_stream()` usamos `yield` para ir devolviendo cada pedacito de texto apenas llega, y el que lo consume usa `async for fragmento in ...`.

---

## Nivel 2 — Arquitectura y Patrones de Diseño

### 4. Contrato abstracto (`ABC` y `@abstractmethod`)
- **Archivo para leer:** `app/clients/base.py`
- **Concepto clave:**
  - `ClienteLLM(ABC)` define el contrato que **todos** los proveedores deben cumplir: tener `generar()` y `generar_stream()`.
  - Gracias a esto, el servidor (`server.py`) y la consola (`main.py`) no necesitan `if proveedor == "openai": ... elif proveedor == "anthropic": ...`. Solo llaman a `cliente.generar(solicitud)`.

### 5. Adaptadores para cada proveedor (OpenAI vs Anthropic)
- **Archivos para leer:** `app/clients/openai.py` y `app/clients/anthropic.py`
- **Qué observar al compararlos:**
  - Cada empresa diseña su SDK diferente:
    - **OpenAI** recibe el `system` dentro de la lista `messages` y usa `max_completion_tokens`.
    - **Anthropic** recibe `system` como parámetro separado fuera de `messages` y usa `max_tokens`.
  - Cada clase traduce tu `SolicitudLLM` al formato de su API (`_preparar_parametros`), traduce los errores de su SDK a tus excepciones del dominio (`_traducir_error`) y devuelve siempre el mismo formato (`RespuestaLLM`).
  - Ambos configuran `max_retries=0` en el SDK para no duplicar reintentos con nuestra propia lógica.

### 6. Patrón Factory + Patrón Decorator (Reintentos)
- **Archivo para leer:** `app/services/factory.py`
- **Conceptos clave:**
  - **Factory (`crear_cliente`):** Centraliza en un solo lugar la decisión de crear `ClienteMock`, `ClienteOpenAI` o `ClienteAnthropic` según la configuración.
  - **Decorator (`ClienteConReintentos`):** También hereda de `ClienteLLM`, envuelve a cualquier cliente base y le agrega reintentos automáticos con **backoff exponencial** (`1s`, `2s`, `4s`...) solo cuando ocurre `ErrorTransitorioLLM`.
  - **Detalle fino en streaming:** Usa `emitio_algo = True` apenas sale el primer fragmento. Si se corta a mitad de respuesta, **no reintenta**, para evitar mezclar texto viejo con uno nuevo.

---

## Nivel 3 — Comunicación Web (Backend ↔ Frontend)

### 7. Servidor HTTP, JSON y Server-Sent Events (SSE)
- **Archivo para leer:** `app/api/server.py` y `run_server.py`
- **Conceptos clave:**
  - **Archivos estáticos (`GET /`):** Cuando abrís `http://127.0.0.1:8000`, el servidor lee y envía `frontend/index.html`, `styles.css` y `app.js`.
  - **API REST con JSON (`GET /api/config`, `POST /api/chat`):** El navegador manda un JSON con tus mensajes y configuración; Python responde con otro JSON (`contenido`, `modelo`, `uso`) y un código HTTP (`200` OK, `400` validación, `401` API key inválida, `503` error temporal).
  - **Streaming con SSE (`POST /api/chat/stream`):** El servidor responde con `Content-Type: text/event-stream` y va escribiendo líneas `data: {"chunk": "..."}\n\n` haciendo `flush()` inmediato por cada fragmento que llega del LLM.

### 8. Frontend: DOM, `fetch`, Historial y Markdown
- **Archivos para leer:** `frontend/index.html`, `frontend/styles.css` y `frontend/app.js`
- **Conceptos clave:**
  - **`fetch()` y `ReadableStream`:** Envía la solicitud al backend. En modo streaming lee el flujo de bytes en un `while (true)` con `reader.read()` y va actualizando el DOM en vivo.
  - **`AbortController`:** Permite cancelar una petición HTTP en vuelo cuando hacés clic en **Detener**.
  - **Historial multi-turno (`conversation = []`):** Los LLMs no tienen memoria propia; en cada pregunta el frontend envía la lista completa de mensajes anteriores (`user` y `assistant`) y la guarda en `sessionStorage`.
  - **Renderizado seguro de Markdown (`renderMarkdown`):** Primero escapa caracteres HTML (`<`, `>`, `&`) para evitar inyección de código (XSS) y después convierte `#`, `**`, listas y bloques ```` ``` ```` en etiquetas HTML limpias.

---

## Checklist para autoevaluarte

Si podés responder estas 6 preguntas con tus palabras, dominás todo el proyecto:

1. ¿Por qué `ClienteLLM` es una clase abstracta (`ABC`) y qué ventaja nos da?
2. ¿Por qué `ErrorAutenticacionLLM` no se reintenta y `ErrorTransitorioLLM` sí?
3. ¿Qué diferencia hay entre `return` en `generar()` y `yield` en `generar_stream()`?
4. ¿Cómo hace el modelo para "recordar" tu pregunta anterior si la API HTTP es sin estado?
5. ¿Qué pasa paso a paso desde que apretás **Preguntar** en el navegador hasta que aparece la primera palabra en pantalla?
6. Si mañana quisieras agregar **Google Gemini** como proveedor, ¿qué 2 o 3 archivos tendrías que tocar?
