import os
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from app.core.schemas import ErrorConfiguracionLLM

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _limpiar_env(valor: str | None) -> str | None:
    """Limpia espacios en blanco; devuelve None si la variable está vacía."""
    if valor is None:
        return None
    limpio = valor.strip()
    return limpio or None


class Configuracion(BaseModel):
    llm_provider: Literal["openai", "anthropic", "mock"] = "mock"
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    openai_model: str = "gpt-5.4-mini"
    anthropic_model: str = "claude-haiku-4-5"
    max_reintentos: int = Field(default=3, ge=1, le=10)
    espera_base_reintento: float = Field(default=1.0, gt=0.0)


def cargar_configuracion() -> Configuracion:
    """Carga y valida la configuración desde el archivo .env y variables de entorno."""
    load_dotenv(PROJECT_ROOT / ".env")

    provider_raw = _limpiar_env(os.getenv("LLM_PROVIDER")) or "mock"
    # Permite comentarios inline en .env por si alguien copia "anthropic # openai | ..."
    provider = provider_raw.split("#", 1)[0].strip().lower()

    datos = {
        "llm_provider": provider,
        "openai_api_key": _limpiar_env(os.getenv("OPENAI_API_KEY")),
        "anthropic_api_key": _limpiar_env(os.getenv("ANTHROPIC_API_KEY")),
        "openai_model": _limpiar_env(os.getenv("OPENAI_MODEL")) or "gpt-5.4-mini",
        "anthropic_model": _limpiar_env(os.getenv("ANTHROPIC_MODEL")) or "claude-haiku-4-5",
    }

    if max_r := _limpiar_env(os.getenv("MAX_REINTENTOS")):
        datos["max_reintentos"] = max_r
    if espera := _limpiar_env(os.getenv("ESPERA_BASE_REINTENTO")):
        datos["espera_base_reintento"] = espera

    try:
        return Configuracion(**datos)
    except ValidationError as exc:
        raise ErrorConfiguracionLLM(
            f"Configuración inválida en .env (LLM_PROVIDER={provider!r}). "
            f"Valores permitidos: 'openai', 'anthropic' o 'mock'. Detalle: {exc}"
        ) from exc
