from collections.abc import AsyncIterator
import anthropic
from anthropic import AsyncAnthropic

from app.clients.base import ClienteLLM
from app.core.schemas import (
    ErrorAutenticacionLLM,
    ErrorConfiguracionLLM,
    ErrorLLM,
    ErrorTransitorioLLM,
    RespuestaLLM,
    SolicitudLLM,
    UsoTokens,
)


class ClienteAnthropic(ClienteLLM):
    """Cliente asíncrono para la API de Anthropic (Claude)."""

    proveedor = "anthropic"

    def __init__(self, api_key: str | None, modelo_default: str = "claude-haiku-4-5") -> None:
        if not api_key:
            raise ErrorConfiguracionLLM(
                "Falta ANTHROPIC_API_KEY en el archivo .env para usar LLM_PROVIDER=anthropic."
            )
        self._client = AsyncAnthropic(api_key=api_key, max_retries=0)
        self._modelo_default = modelo_default

    def _preparar_parametros(self, solicitud: SolicitudLLM) -> dict:
        partes_sistema: list[str] = []
        if solicitud.system:
            partes_sistema.append(solicitud.system)

        mensajes = []
        for m in solicitud.messages:
            if m.role == "system":
                partes_sistema.append(m.content)
            else:
                mensajes.append({"role": m.role, "content": m.content})

        params: dict = {
            "model": solicitud.model or self._modelo_default,
            "max_tokens": solicitud.max_tokens,
            "messages": mensajes,
        }
        if partes_sistema:
            params["system"] = "\n".join(partes_sistema)
        return params

    def _traducir_error(self, exc: Exception) -> ErrorLLM:
        if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
            return ErrorAutenticacionLLM(
                f"Autenticación fallida en Anthropic (revisá tu ANTHROPIC_API_KEY): {exc.message}"
            )
        if isinstance(
            exc,
            (
                anthropic.RateLimitError,
                anthropic.APIConnectionError,
                anthropic.APITimeoutError,
                anthropic.InternalServerError,
            ),
        ):
            return ErrorTransitorioLLM(f"Error temporal en Anthropic: {exc}")
        if isinstance(exc, anthropic.APIStatusError):
            if exc.status_code >= 500 or exc.status_code == 429:
                return ErrorTransitorioLLM(f"Error temporal HTTP {exc.status_code} en Anthropic: {exc.message}")
            return ErrorLLM(f"Error HTTP {exc.status_code} en Anthropic: {exc.message}")
        return ErrorLLM(f"Error inesperado en Anthropic: {exc}")

    async def generar(self, solicitud: SolicitudLLM) -> RespuestaLLM:
        params = self._preparar_parametros(solicitud)
        try:
            response = await self._client.messages.create(**params)
        except anthropic.APIError as exc:
            raise self._traducir_error(exc) from exc

        texto = "".join(
            bloque.text for bloque in response.content if getattr(bloque, "type", None) == "text"
        )
        return RespuestaLLM(
            contenido=texto,
            modelo=response.model,
            proveedor=self.proveedor,
            uso=UsoTokens(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
        )

    async def generar_stream(self, solicitud: SolicitudLLM) -> AsyncIterator[str]:
        params = self._preparar_parametros(solicitud)
        self.ultimo_uso = None
        self.ultimo_modelo = params["model"]
        try:
            async with self._client.messages.stream(**params) as stream:
                async for texto in stream.text_stream:
                    yield texto
                final_msg = await stream.get_final_message()
                self.ultimo_modelo = final_msg.model
                self.ultimo_uso = UsoTokens(
                    input_tokens=final_msg.usage.input_tokens,
                    output_tokens=final_msg.usage.output_tokens,
                )
        except anthropic.APIError as exc:
            raise self._traducir_error(exc) from exc
