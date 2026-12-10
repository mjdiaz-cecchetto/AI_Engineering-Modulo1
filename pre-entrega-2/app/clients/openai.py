from collections.abc import AsyncIterator
import openai
from openai import AsyncOpenAI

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


class ClienteOpenAI(ClienteLLM):
    """Cliente asíncrono para la API de OpenAI."""

    proveedor = "openai"

    def __init__(self, api_key: str | None, modelo_default: str = "gpt-5.4-mini") -> None:
        if not api_key:
            raise ErrorConfiguracionLLM(
                "Falta OPENAI_API_KEY en el archivo .env para usar LLM_PROVIDER=openai."
            )
        self._client = AsyncOpenAI(api_key=api_key, max_retries=0)
        self._modelo_default = modelo_default

    def _preparar_parametros(self, solicitud: SolicitudLLM) -> dict:
        mensajes = []
        if solicitud.system:
            mensajes.append({"role": "system", "content": solicitud.system})
        mensajes.extend({"role": m.role, "content": m.content} for m in solicitud.messages)

        params: dict = {
            "model": solicitud.model or self._modelo_default,
            "max_completion_tokens": solicitud.max_tokens,
            "messages": mensajes,
        }
        if solicitud.temperature is not None:
            params["temperature"] = solicitud.temperature
        return params

    def _traducir_error(self, exc: Exception) -> ErrorLLM:
        if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
            return ErrorAutenticacionLLM(
                f"Autenticación fallida en OpenAI (revisá tu OPENAI_API_KEY): {exc.message}"
            )
        if isinstance(
            exc,
            (
                openai.RateLimitError,
                openai.APIConnectionError,
                openai.APITimeoutError,
                openai.InternalServerError,
            ),
        ):
            return ErrorTransitorioLLM(f"Error temporal en OpenAI: {exc}")
        if isinstance(exc, openai.APIStatusError):
            if exc.status_code >= 500 or exc.status_code == 429:
                return ErrorTransitorioLLM(f"Error temporal HTTP {exc.status_code} en OpenAI: {exc.message}")
            return ErrorLLM(f"Error HTTP {exc.status_code} en OpenAI: {exc.message}")
        return ErrorLLM(f"Error inesperado en OpenAI: {exc}")

    async def generar(self, solicitud: SolicitudLLM) -> RespuestaLLM:
        params = self._preparar_parametros(solicitud)
        try:
            response = await self._client.chat.completions.create(**params)
        except openai.APIError as exc:
            raise self._traducir_error(exc) from exc

        contenido = response.choices[0].message.content or ""
        uso = UsoTokens()
        if response.usage:
            uso = UsoTokens(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
            )
        return RespuestaLLM(
            contenido=contenido,
            modelo=response.model,
            proveedor=self.proveedor,
            uso=uso,
        )

    async def generar_stream(self, solicitud: SolicitudLLM) -> AsyncIterator[str]:
        params = self._preparar_parametros(solicitud)
        self.ultimo_uso = None
        self.ultimo_modelo = params["model"]
        try:
            stream = await self._client.chat.completions.create(
                **params,
                stream=True,
                stream_options={"include_usage": True},
            )
            async for chunk in stream:
                if getattr(chunk, "model", None):
                    self.ultimo_modelo = chunk.model
                if getattr(chunk, "usage", None):
                    self.ultimo_uso = UsoTokens(
                        input_tokens=chunk.usage.prompt_tokens,
                        output_tokens=chunk.usage.completion_tokens,
                    )
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except openai.APIError as exc:
            raise self._traducir_error(exc) from exc
