# Orquestador concurrente de modelos

Simulación de un backend asíncrono en Python 3.12+ que consulta múltiples modelos de IA de forma concurrente, con manejo de timeouts y límite de concurrencia.

## Qué demuestra `main.py`

1. **Simulación de llamadas (`async def` + `await asyncio.sleep`)**: tres corrutinas (`gpt_4_call`, `claude_3_call`, `local_llama_call`) con distintas latencias simuladas, sin usar `time.sleep`.
2. **Orquestación (`asyncio.gather`)**: dispara las tres llamadas simultáneamente (los logs con milisegundos muestran que arrancan al mismo tiempo).
3. **Resiliencia (`asyncio.timeout(2.0)`)**: si el conjunto excede los 2 segundos, captura `TimeoutError`, registra el error y el programa sigue ejecutándose.
4. **Control de flujo (`asyncio.Semaphore(2)`)**: lanza 10 llamadas pero garantiza que solo 2 se ejecuten en simultáneo.

## Cómo ejecutarlo (PowerShell)

```powershell
cd 01_entregable
.\.venv\Scripts\Activate.ps1
python main.py
```
