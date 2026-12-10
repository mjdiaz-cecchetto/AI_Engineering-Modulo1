import asyncio
import json
import logging
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from dotenv import load_dotenv
from pydantic import ValidationError

from app.core.config import cargar_configuracion
from app.core.schemas import (
    ErrorAutenticacionLLM,
    ErrorConfiguracionLLM,
    ErrorLLM,
    ErrorTransitorioLLM,
    Mensaje,
    SolicitudLLM,
)
from app.services.factory import crear_cliente

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
HOST = "127.0.0.1"
PORT = 8000
MAX_ATTACHMENT_CHARS = 150_000

load_dotenv(PROJECT_ROOT / ".env")


def _mapear_error(exc: Exception) -> tuple[int, str, str]:
    """Devuelve (status_code, tipo, mensaje) para errores del dominio LLM."""
    if isinstance(exc, ErrorConfiguracionLLM):
        return HTTPStatus.BAD_REQUEST, "configuracion", str(exc)
    if isinstance(exc, ErrorAutenticacionLLM):
        return HTTPStatus.UNAUTHORIZED, "autenticacion", str(exc)
    if isinstance(exc, ErrorTransitorioLLM):
        return HTTPStatus.SERVICE_UNAVAILABLE, "transitorio", str(exc)
    if isinstance(exc, ValidationError):
        return HTTPStatus.UNPROCESSABLE_ENTITY, "validacion", f"Datos de entrada inválidos: {exc}"
    if isinstance(exc, ErrorLLM):
        return HTTPStatus.BAD_GATEWAY, "proveedor", str(exc)
    return HTTPStatus.INTERNAL_SERVER_ERROR, "interno", f"Error inesperado en el servidor: {exc}"


def _construir_cliente_y_solicitud(payload: dict[str, Any]):
    raw_messages = payload.get("messages")
    mensajes: list[Mensaje] = []

    if isinstance(raw_messages, list) and len(raw_messages) > 0:
        for item in raw_messages:
            if not isinstance(item, dict):
                raise ValueError("Cada elemento de 'messages' debe ser un objeto con 'role' y 'content'.")
            role = str(item.get("role", "")).strip()
            content = str(item.get("content", "")).strip()
            if not content:
                continue
            mensajes.append(Mensaje(role=role, content=content))
        if not mensajes:
            raise ValueError("La lista 'messages' no contiene mensajes válidos.")
    else:
        prompt = str(payload.get("prompt", "")).strip()
        if not prompt:
            raise ValueError("El campo 'prompt' no puede estar vacío.")
        mensajes.append(Mensaje(role="user", content=prompt))

    attachment = payload.get("attachment")
    if isinstance(attachment, dict):
        nombre = str(attachment.get("name", "documento.txt")).strip() or "documento.txt"
        contenido_doc = str(attachment.get("content", ""))
        if len(contenido_doc) > MAX_ATTACHMENT_CHARS:
            raise ValueError(
                f"El archivo '{nombre}' excede el límite máximo permitido ({MAX_ATTACHMENT_CHARS:,} caracteres)."
            )
        if contenido_doc.strip():
            ultimo = mensajes[-1]
            bloque_doc = f"<documento nombre=\"{nombre}\">\n{contenido_doc}\n</documento>\n\n{ultimo.content}"
            mensajes[-1] = Mensaje(role=ultimo.role, content=bloque_doc)

    max_tokens = int(payload.get("max_tokens", 1024))
    temperature_raw = payload.get("temperature")
    temperature = float(temperature_raw) if temperature_raw is not None else None
    system_prompt = payload.get("system")
    if isinstance(system_prompt, str):
        system_prompt = system_prompt.strip() or None

    config = cargar_configuracion()
    provider_override = payload.get("provider")
    if provider_override and provider_override in ("mock", "openai", "anthropic"):
        config = config.model_copy(update={"llm_provider": provider_override})

    cliente = crear_cliente(config)
    solicitud = SolicitudLLM(
        messages=mensajes,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system_prompt,
    )
    return cliente, solicitud


class LLMRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length)
        return json.loads(raw.decode("utf-8"))

    def _serve_static(self, url_path: str) -> None:
        rel_path = "index.html" if url_path in ("/", "") else url_path.lstrip("/")
        target = (FRONTEND_DIR / rel_path).resolve()

        if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Recurso no encontrado.", "tipo": "not_found"})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        content_type = content_type or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type = f"{content_type}; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/config":
            try:
                cfg = cargar_configuracion()
                modelo = (
                    cfg.openai_model
                    if cfg.llm_provider == "openai"
                    else cfg.anthropic_model
                    if cfg.llm_provider == "anthropic"
                    else "mock-llm-v1"
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "provider": cfg.llm_provider,
                        "model": modelo,
                        "has_openai_key": bool(cfg.openai_api_key),
                        "has_anthropic_key": bool(cfg.anthropic_api_key),
                    },
                )
            except ErrorConfiguracionLLM as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": str(exc), "tipo": "configuracion"},
                )
            return

        self._serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path not in ("/api/chat", "/api/chat/stream"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint no encontrado.", "tipo": "not_found"})
            return

        try:
            payload = self._read_json_body()
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON inválido en la solicitud.", "tipo": "validacion"})
            return

        if parsed.path == "/api/chat":
            self._handle_chat(payload)
        else:
            self._handle_chat_stream(payload)

    def _handle_chat(self, payload: dict[str, Any]) -> None:
        try:
            cliente, solicitud = _construir_cliente_y_solicitud(payload)
            respuesta = asyncio.run(cliente.generar(solicitud))
            self._send_json(
                HTTPStatus.OK,
                {
                    "contenido": respuesta.contenido,
                    "modelo": respuesta.modelo,
                    "proveedor": respuesta.proveedor,
                    "uso": {
                        "input_tokens": respuesta.uso.input_tokens,
                        "output_tokens": respuesta.uso.output_tokens,
                        "total_tokens": respuesta.uso.total_tokens,
                    },
                },
            )
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc), "tipo": "validacion"})
        except Exception as exc:
            status, tipo, mensaje = _mapear_error(exc)
            self._send_json(status, {"error": mensaje, "tipo": tipo})

    def _handle_chat_stream(self, payload: dict[str, Any]) -> None:
        try:
            cliente, solicitud = _construir_cliente_y_solicitud(payload)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc), "tipo": "validacion"})
            return
        except Exception as exc:
            status, tipo, mensaje = _mapear_error(exc)
            self._send_json(status, {"error": mensaje, "tipo": tipo})
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        def enviar_evento(data: dict[str, Any]) -> None:
            linea = f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
            self.wfile.write(linea)
            self.wfile.flush()

        async def ejecutar_stream() -> None:
            enviar_evento({"meta": {"proveedor": cliente.proveedor}})
            async for fragmento in cliente.generar_stream(solicitud):
                enviar_evento({"chunk": fragmento})
            uso = cliente.ultimo_uso
            evento_final: dict[str, Any] = {
                "done": True,
                "modelo": cliente.ultimo_modelo,
            }
            if uso is not None:
                evento_final["uso"] = {
                    "input_tokens": uso.input_tokens,
                    "output_tokens": uso.output_tokens,
                    "total_tokens": uso.total_tokens,
                }
            enviar_evento(evento_final)

        try:
            asyncio.run(ejecutar_stream())
        except (BrokenPipeError, ConnectionResetError):
            logger.info("El cliente cerró la conexión durante el streaming.")
        except Exception as exc:
            _, tipo, mensaje = _mapear_error(exc)
            try:
                enviar_evento({"error": mensaje, "tipo": tipo})
            except (BrokenPipeError, ConnectionResetError):
                pass


def run_server(host: str = HOST, port: int = PORT) -> None:
    server = ThreadingHTTPServer((host, port), LLMRequestHandler)
    logger.info("Servidor iniciado en http://%s:%d", host, port)
    logger.info("Presioná Ctrl+C para detenerlo.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Servidor detenido.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
