from typing import Literal
from pydantic import BaseModel, Field


class ErrorLLM(Exception):
    """Error base para cualquier fallo al comunicarse con un proveedor de LLM."""


class ErrorConfiguracionLLM(ErrorLLM):
    """Error en las variables de entorno o configuración del cliente."""


class ErrorAutenticacionLLM(ErrorLLM):
    """API key inválida, expirada o sin permisos (no se debe reintentar)."""


class ErrorTransitorioLLM(ErrorLLM):
    """Error temporal de red, timeout, rate limit o servidor (sí se reintenta)."""


class Mensaje(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(..., min_length=1)


class SolicitudLLM(BaseModel):
    messages: list[Mensaje] = Field(..., min_length=1)
    model: str | None = None
    max_tokens: int = Field(default=512, gt=0, le=8192)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    system: str | None = None


class UsoTokens(BaseModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class RespuestaLLM(BaseModel):
    contenido: str
    modelo: str
    proveedor: str
    uso: UsoTokens = Field(default_factory=UsoTokens)
