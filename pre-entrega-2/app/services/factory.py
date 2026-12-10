import asyncio
import logging
from collections.abc import AsyncIterator

from app.clients import ClienteAnthropic, ClienteLLM, ClienteMock, ClienteOpenAI
from app.core.config import Configuracion, cargar_configuracion
from app.core.schemas import (
    ErrorConfiguracionLLM,
    ErrorTransitorioLLM,
    RespuestaLLM,
    SolicitudLLM,
)

logger = logging.getLogger(__name__)


class ClienteConReintentos(ClienteLLM):
    """Envuelve un ClienteLLM y reintenta automáticamente ante errores transitorios."""

    def __init__(
        self,
        cliente: ClienteLLM,
        max_reintentos: int = 3,
        espera_base: float = 1.0,
    ) -> None:
        self._cliente = cliente
        self._max_reintentos = max_reintentos
        self._espera_base = espera_base
        self.proveedor = cliente.proveedor

    @property
    def ultimo_uso(self):
        return self._cliente.ultimo_uso

    @property
    def ultimo_modelo(self):
        return self._cliente.ultimo_modelo

    async def generar(self, solicitud: SolicitudLLM) -> RespuestaLLM:
        for intento in range(1, self._max_reintentos + 1):
            try:
                return await self._cliente.generar(solicitud)
            except ErrorTransitorioLLM as exc:
                if intento == self._max_reintentos:
                    raise
                espera = self._espera_base * (2 ** (intento - 1))
                logger.warning(
                    "[%s] Error temporal (intento %d/%d): %s. Reintentando en %.1fs...",
                    self.proveedor,
                    intento,
                    self._max_reintentos,
                    exc,
                    espera,
                )
                await asyncio.sleep(espera)
        raise RuntimeError("No se pudo completar la solicitud.")

    async def generar_stream(self, solicitud: SolicitudLLM) -> AsyncIterator[str]:
        for intento in range(1, self._max_reintentos + 1):
            emitio_algo = False
            try:
                async for fragmento in self._cliente.generar_stream(solicitud):
                    emitio_algo = True
                    yield fragmento
                return
            except ErrorTransitorioLLM as exc:
                if emitio_algo or intento == self._max_reintentos:
                    raise
                espera = self._espera_base * (2 ** (intento - 1))
                logger.warning(
                    "[%s] Error temporal al iniciar stream (intento %d/%d): %s. Reintentando en %.1fs...",
                    self.proveedor,
                    intento,
                    self._max_reintentos,
                    exc,
                    espera,
                )
                await asyncio.sleep(espera)


def crear_cliente(config: Configuracion | None = None) -> ClienteLLM:
    """Fábrica que instancia el cliente configurado en .env con soporte de reintentos."""
    cfg = config or cargar_configuracion()

    if cfg.llm_provider == "mock":
        cliente_base: ClienteLLM = ClienteMock()
    elif cfg.llm_provider == "openai":
        cliente_base = ClienteOpenAI(
            api_key=cfg.openai_api_key,
            modelo_default=cfg.openai_model,
        )
    elif cfg.llm_provider == "anthropic":
        cliente_base = ClienteAnthropic(
            api_key=cfg.anthropic_api_key,
            modelo_default=cfg.anthropic_model,
        )
    else:
        raise ErrorConfiguracionLLM(f"Proveedor no soportado: {cfg.llm_provider!r}")

    return ClienteConReintentos(
        cliente=cliente_base,
        max_reintentos=cfg.max_reintentos,
        espera_base=cfg.espera_base_reintento,
    )
