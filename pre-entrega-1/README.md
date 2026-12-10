# pre-entrega-1 — Unified Async LLM Client

Cliente asíncrono unificado para consultar modelos de lenguaje (**OpenAI**, **Anthropic** y **mock**) mediante una interfaz común, validación con **Pydantic**, reintentos ante errores temporales y soporte para respuesta normal y en streaming.

## Estructura del proyecto

```text
pre-entrega-1/
├── schemas.py           # Modelos Pydantic y excepciones del dominio
├── config.py            # Lectura y validación del archivo .env
├── base.py              # Contrato abstracto ClienteLLM
├── cliente_mock.py      # Cliente simulado (sin API key ni costos)
├── cliente_openai.py    # Cliente asíncrono para OpenAI
├── cliente_anthropic.py # Cliente asíncrono para Anthropic (Claude)
├── fabrica.py           # Selección de cliente + reintentos con backoff
├── main.py              # Prueba de "¿Qué es la entropía?" normal y en streaming
├── requirements.txt     # Dependencias del proyecto
├── .env.example         # Plantilla de variables de entorno
├── .gitignore           # Ignora .env, .venv/ y __pycache__/
└── README.md
```

## Requisitos

- Python 3.12+

## Instalación

### 1. Crear y activar el entorno virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Configurar variables de entorno

Copiá `.env.example` a `.env` y completá el proveedor y tu API key:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Ejemplo de `.env`:
```env
LLM_PROVIDER=anthropic
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
```

> Nunca subas tu archivo `.env` a GitHub (ya está incluido en `.gitignore`).

## Cómo correrlo

```bash
python main.py
```

`main.py` consulta `"¿Qué es la entropía?"` dos veces:
1. En **modo normal** (esperando la respuesta completa y mostrando uso de tokens).
2. En **modo streaming** (imprimiendo fragmentos en tiempo real).

### Probar distintos proveedores

Cambiá `LLM_PROVIDER` en `.env` entre:
- `mock` (funciona sin claves ni conexión a internet)
- `anthropic` (requiere `ANTHROPIC_API_KEY`)
- `openai` (requiere `OPENAI_API_KEY`)

Si la API key es inválida o falta, el programa muestra un mensaje claro de error y finaliza sin caerse.
