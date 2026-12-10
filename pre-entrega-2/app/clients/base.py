from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.core.schemas import RespuestaLLM, SolicitudLLM, UsoTokens


class ClienteLLM(ABC):
    """Contrato común que deben implementar todos los clientes de LLM."""

    proveedor: str
    ultimo_uso: UsoTokens | None = None
    ultimo_modelo: str | None = None

    @abstractmethod
    async def generar(self, solicitud: SolicitudLLM) -> RespuestaLLM:
        """Envía una solicitud y devuelve la respuesta completa."""

    @abstractmethod
    def generar_stream(self, solicitud: SolicitudLLM) -> AsyncIterator[str]:
        """Envía una solicitud y devuelve fragmentos de texto a medida que llegan."""
