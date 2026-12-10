import asyncio
from collections.abc import AsyncIterator

from app.clients.base import ClienteLLM
from app.core.schemas import RespuestaLLM, SolicitudLLM, UsoTokens


class ClienteMock(ClienteLLM):
    """Cliente simulado para pruebas locales sin conexión ni consumo de créditos."""

    proveedor = "mock"

    def __init__(self, modelo: str = "mock-llm-v1") -> None:
        self._modelo = modelo

    def _construir_texto(self, solicitud: SolicitudLLM) -> str:
        ultima_pregunta = solicitud.messages[-1].content.lower()
        if "entrop" in ultima_pregunta:
            return (
                "La entropía es una magnitud física que mide el grado de desorden "
                "o incertidumbre de un sistema. Según la segunda ley de la termodinámica, "
                "en un sistema aislado la entropía tiende a aumentar con el tiempo."
            )
        return f"[MOCK] Respuesta simulada para: {solicitud.messages[-1].content}"

    async def generar(self, solicitud: SolicitudLLM) -> RespuestaLLM:
        await asyncio.sleep(0.2)
        texto = self._construir_texto(solicitud)
        modelo = solicitud.model or self._modelo
        input_tokens = sum(len(m.content.split()) for m in solicitud.messages)
        output_tokens = len(texto.split())
        return RespuestaLLM(
            contenido=texto,
            modelo=modelo,
            proveedor=self.proveedor,
            uso=UsoTokens(input_tokens=input_tokens, output_tokens=output_tokens),
        )

    async def generar_stream(self, solicitud: SolicitudLLM) -> AsyncIterator[str]:
        texto = self._construir_texto(solicitud)
        self.ultimo_modelo = solicitud.model or self._modelo
        self.ultimo_uso = UsoTokens(
            input_tokens=sum(len(m.content.split()) for m in solicitud.messages),
            output_tokens=len(texto.split()),
        )
        palabras = texto.split(" ")
        for i, palabra in enumerate(palabras):
            await asyncio.sleep(0.04)
            yield palabra if i == len(palabras) - 1 else f"{palabra} "
