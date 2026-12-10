import asyncio
import logging

from app.core.config import cargar_configuracion
from app.core.schemas import (
    ErrorAutenticacionLLM,
    ErrorConfiguracionLLM,
    ErrorLLM,
    Mensaje,
    SolicitudLLM,
)
from app.services.factory import crear_cliente

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)

PROMPT = "¿Qué es la entropía?"


async def main() -> None:
    try:
        config = cargar_configuracion()
        cliente = crear_cliente(config)
    except ErrorConfiguracionLLM as exc:
        print(f"[Error de configuración] {exc}")
        return

    solicitud = SolicitudLLM(
        messages=[Mensaje(role="user", content=PROMPT)],
        max_tokens=300,
    )

    print(f"Proveedor activo: {cliente.proveedor}")
    print(f"Pregunta: {PROMPT}\n")

    # 1. Respuesta normal
    print("=== Respuesta normal ===")
    try:
        respuesta = await cliente.generar(solicitud)
        print(respuesta.contenido)
        print(
            f"\n[Modelo: {respuesta.modelo} | "
            f"Tokens entrada: {respuesta.uso.input_tokens} | "
            f"Tokens salida: {respuesta.uso.output_tokens}]"
        )
    except ErrorAutenticacionLLM as exc:
        print(f"[Error de autenticación] {exc}")
        return
    except ErrorLLM as exc:
        print(f"[Error al consultar el LLM] {exc}")
        return

    # 2. Respuesta en streaming
    print("\n=== Respuesta en streaming ===")
    try:
        async for fragmento in cliente.generar_stream(solicitud):
            print(fragmento, end="", flush=True)
        print()
    except ErrorAutenticacionLLM as exc:
        print(f"\n[Error de autenticación en streaming] {exc}")
    except ErrorLLM as exc:
        print(f"\n[Error en streaming] {exc}")


if __name__ == "__main__":
    asyncio.run(main())
