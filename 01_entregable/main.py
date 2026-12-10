import asyncio
import logging
import time
from typing import Awaitable, Callable

# Configuración de logs con timestamp en milisegundos para observar la concurrencia
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s.%(msecs)03d | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("orquestador")


# --- 1. Simulación de llamadas a modelos (solo asyncio.sleep, sin time.sleep) ---


async def gpt_4_call(prompt: str, delay: float = 1.2) -> str:
    logger.info("[gpt-4]       Iniciando llamada (latencia simulada: %.1fs)...", delay)
    await asyncio.sleep(delay)
    logger.info("[gpt-4]       Respuesta recibida.")
    return f"GPT-4 respondió a: '{prompt}'"


async def claude_3_call(prompt: str, delay: float = 0.8) -> str:
    logger.info("[claude-3]    Iniciando llamada (latencia simulada: %.1fs)...", delay)
    await asyncio.sleep(delay)
    logger.info("[claude-3]    Respuesta recibida.")
    return f"Claude-3 respondió a: '{prompt}'"


async def local_llama_call(prompt: str, delay: float = 1.5) -> str:
    logger.info("[local-llama] Iniciando llamada (latencia simulada: %.1fs)...", delay)
    await asyncio.sleep(delay)
    logger.info("[local-llama] Respuesta recibida.")
    return f"Local-Llama respondió a: '{prompt}'"


# --- 2 y 3. Orquestación concurrente (asyncio.gather) + Resiliencia (asyncio.timeout) ---


async def orquestar_modelos(
    prompt: str,
    timeout_segundos: float = 2.0,
    delay_gpt: float = 1.2,
    delay_claude: float = 0.8,
    delay_llama: float = 1.5,
) -> list[str] | None:
    inicio = time.perf_counter()
    try:
        async with asyncio.timeout(timeout_segundos):
            resultados = await asyncio.gather(
                gpt_4_call(prompt, delay=delay_gpt),
                claude_3_call(prompt, delay=delay_claude),
                local_llama_call(prompt, delay=delay_llama),
            )
    except TimeoutError:
        duracion = time.perf_counter() - inicio
        logger.error(
            "TimeoutError: la ejecución superó el límite de %.1fs (cancelada a los %.2fs). "
            "El programa continúa sin detenerse.",
            timeout_segundos,
            duracion,
        )
        return None

    duracion = time.perf_counter() - inicio
    logger.info("Todas las llamadas finalizaron en %.2fs.", duracion)
    return list(resultados)


# --- 4. Control de flujo con asyncio.Semaphore (10 llamadas, máximo 2 simultáneas) ---


async def ejecutar_con_semaforo(
    total_llamadas: int = 10,
    max_concurrentes: int = 2,
) -> list[str]:
    semaforo = asyncio.Semaphore(max_concurrentes)
    modelos: list[tuple[str, Callable[[str, float], Awaitable[str]]]] = [
        ("gpt-4", gpt_4_call),
        ("claude-3", claude_3_call),
        ("local-llama", local_llama_call),
    ]
    activas = 0

    async def tarea_controlada(indice: int) -> str:
        nonlocal activas
        nombre_modelo, funcion_modelo = modelos[indice % len(modelos)]
        logger.info("[Tarea %02d - %s] En cola esperando semáforo...", indice, nombre_modelo)
        async with semaforo:
            activas += 1
            logger.info(
                "[Tarea %02d - %s] ADQUIRIÓ semáforo (en ejecución simultánea: %d/%d)",
                indice,
                nombre_modelo,
                activas,
                max_concurrentes,
            )
            try:
                resultado = await funcion_modelo(f"Consulta #{indice}", delay=0.5)
                return f"Tarea {indice:02d} -> {resultado}"
            finally:
                activas -= 1
                logger.info(
                    "[Tarea %02d - %s] LIBERÓ semáforo (en ejecución simultánea: %d/%d)",
                    indice,
                    nombre_modelo,
                    activas,
                    max_concurrentes,
                )

    inicio = time.perf_counter()
    resultados = await asyncio.gather(*(tarea_controlada(i) for i in range(1, total_llamadas + 1)))
    duracion = time.perf_counter() - inicio
    logger.info(
        "Se completaron %d tareas con un máximo de %d en paralelo en %.2fs.",
        total_llamadas,
        max_concurrentes,
        duracion,
    )
    return list(resultados)


async def main() -> None:
    prompt = "¿Qué es la entropía?"

    logger.info("=== PRUEBA 1: Orquestación concurrente dentro del timeout (2.0s) ===")
    resultados = await orquestar_modelos(
        prompt,
        timeout_segundos=2.0,
        delay_gpt=1.2,
        delay_claude=0.8,
        delay_llama=1.5,
    )
    if resultados:
        for r in resultados:
            logger.info("Resultado -> %s", r)

    logger.info("")
    logger.info("=== PRUEBA 2: Resiliencia ante TimeoutError (una llamada tarda 3.0s > 2.0s) ===")
    await orquestar_modelos(
        prompt,
        timeout_segundos=2.0,
        delay_gpt=1.0,
        delay_claude=0.6,
        delay_llama=3.0,
    )

    logger.info("")
    logger.info("=== PRUEBA 3: Control de flujo con Semaphore (10 llamadas, máximo 2 simultáneas) ===")
    await ejecutar_con_semaforo(total_llamadas=10, max_concurrentes=2)


if __name__ == "__main__":
    asyncio.run(main())
