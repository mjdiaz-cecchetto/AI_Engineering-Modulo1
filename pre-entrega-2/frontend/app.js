const form = document.getElementById("prompt-form");
const promptInput = document.getElementById("prompt-input");
const inputWrapper = document.getElementById("input-wrapper");
const chatFeed = document.getElementById("chat-feed");
const emptyState = document.getElementById("empty-state");
const outputWrapper = document.getElementById("output-wrapper");
const skeletonOverlay = document.getElementById("skeleton-overlay");
const providerSelect = document.getElementById("provider-select");
const charCounter = document.getElementById("char-counter");
const turnBadge = document.getElementById("turn-badge");

// Configuración avanzada
const systemInput = document.getElementById("system-input");
const clearSystemBtn = document.getElementById("clear-system-btn");
const tempSlider = document.getElementById("temp-slider");
const tempValue = document.getElementById("temp-value");
const tokensSlider = document.getElementById("tokens-slider");
const tokensValue = document.getElementById("tokens-value");
const advancedBadge = document.getElementById("advanced-badge");
const presetChips = document.querySelectorAll(".preset-chip");

// Adjunto de archivo
const fileInput = document.getElementById("file-input");
const attachBtn = document.getElementById("attach-btn");
const attachmentBar = document.getElementById("attachment-bar");
const attachmentNameEl = document.getElementById("attachment-name");
const attachmentSizeEl = document.getElementById("attachment-size");
const removeAttachmentBtn = document.getElementById("remove-attachment-btn");

const sendBtn = document.getElementById("send-btn");
const sendBtnText = document.getElementById("send-btn-text");
const btnSpinner = document.getElementById("btn-spinner");
const cancelBtn = document.getElementById("cancel-btn");
const clearBtn = document.getElementById("clear-btn");
const copyBtn = document.getElementById("copy-btn");
const newChatBtn = document.getElementById("new-chat-btn");

const loadingPanel = document.getElementById("loading-panel");
const loadingText = document.getElementById("loading-text");

const errorBanner = document.getElementById("error-banner");
const errorBadge = document.getElementById("error-badge");
const errorTitle = document.getElementById("error-title");
const errorMessage = document.getElementById("error-message");
const retryBtn = document.getElementById("retry-btn");
const dismissErrorBtn = document.getElementById("dismiss-error-btn");

const statusDot = document.getElementById("status-dot");
const statusText = document.getElementById("status-text");

const metaBar = document.getElementById("meta-bar");
const metaProvider = document.getElementById("meta-provider");
const metaModel = document.getElementById("meta-model");
const metaTokens = document.getElementById("meta-tokens");
const metaTime = document.getElementById("meta-time");

const modeButtons = document.querySelectorAll(".mode-btn");
const chips = document.querySelectorAll(".chip:not(.preset-chip)");

const STORAGE_KEY = "pre_entrega_2_conversation";
const MAX_FILE_BYTES = 100 * 1024; // 100 KB
const ALLOWED_EXTENSIONS = [
  ".txt", ".md", ".py", ".js", ".ts", ".html", ".css",
  ".json", ".csv", ".yaml", ".yml", ".sql", ".log",
];

let currentMode = "stream";
let abortController = null;
let defaultConfig = { provider: "mock", model: "mock-llm-v1" };
let conversation = []; // [{ role, content, displayContent?, attachmentName? }]
let currentAttachment = null; // { name: string, size: number, content: string }
let lastFailedPayload = null;

const ERROR_LABELS = {
  autenticacion: { badge: "Autenticación", title: "API key inválida o sin permisos" },
  configuracion: { badge: "Configuración", title: "Revisá tu archivo .env" },
  transitorio: { badge: "Temporal", title: "Error temporal del proveedor" },
  validacion: { badge: "Validación", title: "Revisá los datos ingresados" },
  proveedor: { badge: "Proveedor LLM", title: "El proveedor devolvió un error" },
  red: { badge: "Conexión", title: "No se pudo conectar con el servidor" },
  interno: { badge: "Servidor", title: "Error interno del servidor" },
};

/* ---------- Renderizador seguro de Markdown ---------- */

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInlineMarkdown(escapedText) {
  const inlineCodes = [];
  let text = escapedText.replace(/`([^`\n]+)`/g, (_, code) => {
    const idx = inlineCodes.length;
    inlineCodes.push(`<code class="inline-code">${code}</code>`);
    return `@@INLINECODE_${idx}@@`;
  });

  // Links seguros (http/https)
  text = text.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
  );

  // Negrita + cursiva, negrita, cursiva
  text = text.replace(/\*\*\*([^*]+)\*\*\*/g, "<strong><em>$1</em></strong>");
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/__([^_]+)__/g, "<strong>$1</strong>");
  text = text.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");

  // Restaurar inline code
  text = text.replace(/@@INLINECODE_(\d+)@@/g, (_, idx) => inlineCodes[Number(idx)]);
  return text;
}

function renderMarkdown(rawText, isStreaming = false) {
  if (!rawText) {
    return isStreaming ? '<span class="streaming-cursor"></span>' : "";
  }

  const normalized = rawText.replace(/\r\n/g, "\n");
  const codeBlocks = [];

  // Extrae bloques de código fenced (incluye bloque abierto durante streaming)
  const withPlaceholders = normalized.replace(
    /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)(?:```|$)/g,
    (_, lang, code) => {
      const idx = codeBlocks.length;
      const safeLang = escapeHtml(lang || "texto");
      const safeCode = escapeHtml(code.replace(/\n$/, ""));
      codeBlocks.push(
        `<div class="code-block">` +
          `<div class="code-block-header">` +
            `<span>${safeLang}</span>` +
            `<button type="button" class="msg-copy-btn code-copy-btn">Copiar</button>` +
          `</div>` +
          `<pre><code>${safeCode}</code></pre>` +
        `</div>`
      );
      return `\n@@CODEBLOCK_${idx}@@\n`;
    }
  );

  const lines = withPlaceholders.split("\n");
  const htmlParts = [];
  let listType = null; // "ul" | "ol"
  let paragraphLines = [];

  const flushParagraph = () => {
    if (!paragraphLines.length) return;
    const joined = paragraphLines.map((l) => formatInlineMarkdown(escapeHtml(l))).join("<br>");
    htmlParts.push(`<p>${joined}</p>`);
    paragraphLines = [];
  };

  const closeList = () => {
    if (!listType) return;
    htmlParts.push(`</${listType}>`);
    listType = null;
  };

  for (const line of lines) {
    const trimmed = line.trim();

    if (!trimmed) {
      flushParagraph();
      closeList();
      continue;
    }

    const codeMatch = trimmed.match(/^@@CODEBLOCK_(\d+)@@$/);
    if (codeMatch) {
      flushParagraph();
      closeList();
      htmlParts.push(codeBlocks[Number(codeMatch[1])]);
      continue;
    }

    if (/^([-*_])\1{2,}$/.test(trimmed)) {
      flushParagraph();
      closeList();
      htmlParts.push("<hr>");
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      flushParagraph();
      closeList();
      const level = headingMatch[1].length;
      htmlParts.push(`<h${level}>${formatInlineMarkdown(escapeHtml(headingMatch[2]))}</h${level}>`);
      continue;
    }

    const quoteMatch = trimmed.match(/^>\s?(.*)$/);
    if (quoteMatch) {
      flushParagraph();
      closeList();
      htmlParts.push(`<blockquote>${formatInlineMarkdown(escapeHtml(quoteMatch[1]))}</blockquote>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*+]\s+(.+)$/);
    if (ulMatch) {
      flushParagraph();
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        htmlParts.push("<ul>");
      }
      htmlParts.push(`<li>${formatInlineMarkdown(escapeHtml(ulMatch[1]))}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      flushParagraph();
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        htmlParts.push("<ol>");
      }
      htmlParts.push(`<li>${formatInlineMarkdown(escapeHtml(olMatch[1]))}</li>`);
      continue;
    }

    closeList();
    paragraphLines.push(line);
  }

  flushParagraph();
  closeList();

  let html = htmlParts.join("\n");
  if (isStreaming) {
    html += '<span class="streaming-cursor" aria-hidden="true"></span>';
  }
  return html;
}

/* ---------- Persistencia y UI del historial ---------- */

function guardarHistorial() {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(conversation));
  } catch {
    // Ignorar si sessionStorage no está disponible
  }
}

function cargarHistorialGuardado() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      conversation = parsed.filter(
        (m) => m && (m.role === "user" || m.role === "assistant") && typeof m.content === "string"
      );
    }
  } catch {
    conversation = [];
  }
}

function actualizarContadoresHistorial() {
  const count = conversation.length;
  turnBadge.textContent = `${count} ${count === 1 ? "mensaje" : "mensajes"}`;
  const hasMessages = count > 0;
  newChatBtn.classList.toggle("hidden", !hasMessages);
  const hasAssistant = conversation.some((m) => m.role === "assistant" && m.content);
  copyBtn.classList.toggle("hidden", !hasAssistant);
  emptyState.classList.toggle("hidden", hasMessages);
}

function crearElementoMensaje(role, content, isStreaming = false, attachmentName = null) {
  const item = document.createElement("article");
  item.className = `message-item message-${role}`;

  const header = document.createElement("div");
  header.className = "message-header";

  const roleSpan = document.createElement("span");
  roleSpan.className = "message-role";
  roleSpan.textContent = role === "user" ? "Vos" : "Asistente";
  header.appendChild(roleSpan);

  if (role === "assistant") {
    const copyMsgBtn = document.createElement("button");
    copyMsgBtn.type = "button";
    copyMsgBtn.className = "msg-copy-btn assistant-copy-btn";
    copyMsgBtn.textContent = "Copiar";
    copyMsgBtn.dataset.raw = content;
    header.appendChild(copyMsgBtn);
  }

  item.appendChild(header);

  if (role === "user" && attachmentName) {
    const tag = document.createElement("span");
    tag.className = "msg-attachment-tag";
    tag.textContent = `📎 ${attachmentName}`;
    item.appendChild(tag);
  }

  const body = document.createElement("div");
  if (role === "user") {
    body.className = "message-user-text";
    body.textContent = content;
  } else {
    body.className = "md-body";
    body.innerHTML = renderMarkdown(content, isStreaming);
  }
  item.appendChild(body);

  return { item, body };
}

function renderizarHistorialCompleto() {
  chatFeed.querySelectorAll(".message-item").forEach((el) => el.remove());
  for (const msg of conversation) {
    const visibleText = msg.displayContent ?? msg.content;
    const { item } = crearElementoMensaje(msg.role, visibleText, false, msg.attachmentName || null);
    chatFeed.appendChild(item);
  }
  actualizarContadoresHistorial();
  chatFeed.scrollTop = chatFeed.scrollHeight;
}

/* ---------- Configuración avanzada y archivos adjuntos ---------- */

function actualizarBadgeAvanzado() {
  const temp = Number(tempSlider.value).toFixed(1);
  const tokens = tokensSlider.value;
  const tieneSystem = systemInput.value.trim().length > 0;
  tempValue.textContent = temp;
  tokensValue.textContent = tokens;
  clearSystemBtn.classList.toggle("hidden", !tieneSystem);
  advancedBadge.textContent = tieneSystem
    ? `System activo · temp ${temp} · ${tokens} tok`
    : `temp ${temp} · ${tokens} tok`;
}

function formatearTamano(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

async function cargarArchivo(file) {
  ocultarError();
  if (!file) return;

  const nombre = file.name || "archivo.txt";
  const ext = nombre.includes(".") ? `.${nombre.split(".").pop().toLowerCase()}` : "";
  if (ext && !ALLOWED_EXTENSIONS.includes(ext)) {
    mostrarError(
      "validacion",
      `Formato no soportado (${ext}). Usá archivos de texto o código: ${ALLOWED_EXTENSIONS.join(", ")}.`
    );
    return;
  }

  if (file.size > MAX_FILE_BYTES) {
    mostrarError(
      "validacion",
      `El archivo "${nombre}" pesa ${formatearTamano(file.size)} y supera el máximo de 100 KB.`
    );
    return;
  }

  try {
    const contenido = await file.text();
    if (!contenido.trim()) {
      mostrarError("validacion", `El archivo "${nombre}" está vacío.`);
      return;
    }
    currentAttachment = { name: nombre, size: file.size, content: contenido };
    attachmentNameEl.textContent = nombre;
    attachmentSizeEl.textContent = `(${formatearTamano(file.size)})`;
    attachmentBar.classList.remove("hidden");
  } catch {
    mostrarError("validacion", `No se pudo leer el archivo "${nombre}".`);
  }
}

function quitarAdjunto() {
  currentAttachment = null;
  fileInput.value = "";
  attachmentBar.classList.add("hidden");
}

/* ---------- Estado y utilidades ---------- */

async function cargarConfig() {
  try {
    const res = await fetch("/api/config");
    const data = await res.json();
    if (!res.ok) {
      setStatus("offline", "Error en .env");
      mostrarError(data.tipo || "configuracion", data.error || "Configuración inválida.");
      return;
    }
    defaultConfig = data;
    setStatus("online", `${data.provider} · ${data.model}`);
  } catch {
    setStatus("offline", "Servidor desconectado");
    mostrarError(
      "red",
      "No se pudo conectar con el servidor. Asegurate de iniciarlo con: python run_server.py"
    );
  }
}

function setStatus(state, text) {
  statusDot.className = `status-dot ${state}`;
  statusText.textContent = text;
}

function setLoading(isLoading, message = "Consultando al modelo...", showSkeleton = false) {
  sendBtn.disabled = isLoading;
  promptInput.disabled = isLoading;
  providerSelect.disabled = isLoading;
  newChatBtn.disabled = isLoading;
  attachBtn.disabled = isLoading;
  systemInput.disabled = isLoading;
  tempSlider.disabled = isLoading;
  tokensSlider.disabled = isLoading;
  btnSpinner.classList.toggle("hidden", !isLoading);
  sendBtnText.textContent = isLoading ? "Generando..." : "Preguntar";
  cancelBtn.classList.toggle("hidden", !isLoading);
  loadingPanel.classList.toggle("hidden", !isLoading);
  loadingText.textContent = message;
  skeletonOverlay.classList.toggle("hidden", !(isLoading && showSkeleton));
  outputWrapper.classList.toggle("streaming", isLoading);
}

function mostrarError(tipo, mensaje) {
  const info = ERROR_LABELS[tipo] || { badge: "Error", title: "Ocurrió un error" };
  errorBadge.textContent = info.badge;
  errorTitle.textContent = info.title;
  errorMessage.textContent = mensaje;

  errorBanner.classList.remove("hidden");
  errorBanner.style.animation = "none";
  void errorBanner.offsetWidth;
  errorBanner.style.animation = "";
}

function ocultarError() {
  errorBanner.classList.add("hidden");
}

function mostrarMeta({ proveedor, modelo, uso, elapsedMs }) {
  metaProvider.textContent = `Proveedor: ${proveedor || defaultConfig.provider}`;
  metaModel.textContent = `Modelo: ${modelo || "—"}`;
  metaTime.textContent = `Tiempo: ${(elapsedMs / 1000).toFixed(2)}s`;

  if (uso && (uso.input_tokens || uso.output_tokens)) {
    metaTokens.textContent = `Tokens: ${uso.input_tokens} in / ${uso.output_tokens} out (${uso.total_tokens} total)`;
    metaTokens.classList.remove("hidden");
  } else {
    metaTokens.classList.add("hidden");
  }
  metaBar.classList.remove("hidden");
}

async function copiarTexto(texto, boton) {
  try {
    await navigator.clipboard.writeText(texto);
    const original = boton.textContent;
    boton.textContent = "✓ Copiado";
    setTimeout(() => {
      boton.textContent = original;
    }, 1500);
  } catch {
    // Fallback silencioso
  }
}

/* ---------- Envío de consultas (Normal & Streaming) ---------- */

async function enviarConsulta(retryOverride = null) {
  const prompt = (retryOverride ? retryOverride.prompt : promptInput.value).trim();
  const attachmentToUse = retryOverride ? retryOverride.attachment : currentAttachment;
  ocultarError();

  if (!prompt) {
    mostrarError("validacion", "Escribí una pregunta antes de enviar.");
    promptInput.focus();
    return;
  }

  lastFailedPayload = null;
  const userContentParaLLM = attachmentToUse
    ? `<documento nombre="${attachmentToUse.name}">\n${attachmentToUse.content}\n</documento>\n\n${prompt}`
    : prompt;

  const userTurnRecord = {
    role: "user",
    content: userContentParaLLM,
    displayContent: prompt,
    attachmentName: attachmentToUse ? attachmentToUse.name : null,
  };

  const mensajesAEnviar = [
    ...conversation.map((m) => ({ role: m.role, content: m.content })),
    { role: "user", content: userContentParaLLM },
  ];

  // Mostrar mensaje del usuario inmediatamente en el feed (sin volcar el archivo crudo)
  const { item: userEl } = crearElementoMensaje("user", prompt, false, userTurnRecord.attachmentName);
  emptyState.classList.add("hidden");
  chatFeed.appendChild(userEl);
  chatFeed.scrollTop = chatFeed.scrollHeight;

  abortController = new AbortController();
  const systemText = systemInput.value.trim();
  const payload = {
    messages: mensajesAEnviar,
    provider: providerSelect.value || undefined,
    max_tokens: Number(tokensSlider.value),
    temperature: Number(tempSlider.value),
    system: systemText || undefined,
  };

  const retryContext = { prompt, attachment: attachmentToUse };
  const startTime = performance.now();
  const isFirstTurn = conversation.length === 0;

  if (currentMode === "stream") {
    await ejecutarStreaming(payload, userTurnRecord, retryContext, userEl, startTime, isFirstTurn);
  } else {
    await ejecutarNormal(payload, userTurnRecord, retryContext, userEl, startTime, isFirstTurn);
  }
}

async function ejecutarNormal(payload, userTurnRecord, retryContext, userEl, startTime, isFirstTurn) {
  setLoading(true, "Esperando respuesta completa del modelo...", isFirstTurn);
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: abortController.signal,
    });
    const data = await res.json();

    if (!res.ok) {
      userEl.remove();
      lastFailedPayload = retryContext;
      actualizarContadoresHistorial();
      mostrarError(data.tipo || "proveedor", data.error || `Error HTTP ${res.status}`);
      return;
    }

    const contenido = data.contenido || "";
    conversation.push(userTurnRecord);
    conversation.push({ role: "assistant", content: contenido });
    guardarHistorial();

    const { item: assistantEl } = crearElementoMensaje("assistant", contenido, false);
    chatFeed.appendChild(assistantEl);
    chatFeed.scrollTop = chatFeed.scrollHeight;

    promptInput.value = "";
    charCounter.textContent = "0 caracteres";
    quitarAdjunto();
    actualizarContadoresHistorial();
    mostrarMeta({
      proveedor: data.proveedor,
      modelo: data.modelo,
      uso: data.uso,
      elapsedMs: performance.now() - startTime,
    });
  } catch (err) {
    userEl.remove();
    lastFailedPayload = retryContext;
    actualizarContadoresHistorial();
    if (err.name === "AbortError") {
      mostrarError("validacion", "Consulta cancelada por el usuario.");
    } else {
      mostrarError("red", "Error de red al comunicarse con el servidor local.");
    }
  } finally {
    setLoading(false);
    abortController = null;
    promptInput.focus();
  }
}

async function ejecutarStreaming(payload, userTurnRecord, retryContext, userEl, startTime, isFirstTurn) {
  setLoading(true, "Conectando en modo streaming...", isFirstTurn);
  let proveedorActivo = payload.provider || defaultConfig.provider;
  let modeloActivo = null;
  let usoFinal = null;
  let acumulado = "";
  let assistantEl = null;
  let assistantBody = null;

  try {
    const res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: abortController.signal,
    });

    const contentType = res.headers.get("Content-Type") || "";
    if (!res.ok || contentType.includes("application/json")) {
      const data = await res.json();
      userEl.remove();
      lastFailedPayload = retryContext;
      actualizarContadoresHistorial();
      mostrarError(data.tipo || "proveedor", data.error || `Error HTTP ${res.status}`);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const rawEvent of events) {
        const line = rawEvent.trim();
        if (!line.startsWith("data:")) continue;

        const parsed = JSON.parse(line.slice(5).trim());
        if (parsed.meta?.proveedor) {
          proveedorActivo = parsed.meta.proveedor;
        }
        if (parsed.chunk) {
          if (!assistantEl) {
            skeletonOverlay.classList.add("hidden");
            loadingText.textContent = "Recibiendo respuesta en tiempo real...";
            const created = crearElementoMensaje("assistant", "", true);
            assistantEl = created.item;
            assistantBody = created.body;
            chatFeed.appendChild(assistantEl);
          }
          acumulado += parsed.chunk;
          assistantBody.innerHTML = renderMarkdown(acumulado, true);
          chatFeed.scrollTop = chatFeed.scrollHeight;
        }
        if (parsed.done) {
          if (parsed.modelo) modeloActivo = parsed.modelo;
          if (parsed.uso) usoFinal = parsed.uso;
        }
        if (parsed.error) {
          if (!acumulado) {
            userEl.remove();
            if (assistantEl) assistantEl.remove();
            lastFailedPayload = retryContext;
            actualizarContadoresHistorial();
          }
          mostrarError(parsed.tipo || "proveedor", parsed.error);
          return;
        }
      }
    }

    if (assistantEl && assistantBody) {
      assistantBody.innerHTML = renderMarkdown(acumulado, false);
      const msgCopy = assistantEl.querySelector(".assistant-copy-btn");
      if (msgCopy) msgCopy.dataset.raw = acumulado;
    }

    conversation.push(userTurnRecord);
    conversation.push({ role: "assistant", content: acumulado });
    guardarHistorial();

    promptInput.value = "";
    charCounter.textContent = "0 caracteres";
    quitarAdjunto();
    actualizarContadoresHistorial();
    mostrarMeta({
      proveedor: proveedorActivo,
      modelo: modeloActivo || (proveedorActivo === defaultConfig.provider ? defaultConfig.model : "streaming"),
      uso: usoFinal,
      elapsedMs: performance.now() - startTime,
    });
  } catch (err) {
    if (err.name === "AbortError") {
      if (acumulado && assistantEl && assistantBody) {
        assistantBody.innerHTML = renderMarkdown(acumulado, false);
        const msgCopy = assistantEl.querySelector(".assistant-copy-btn");
        if (msgCopy) msgCopy.dataset.raw = acumulado;
        conversation.push(userTurnRecord);
        conversation.push({ role: "assistant", content: acumulado });
        guardarHistorial();
        promptInput.value = "";
        charCounter.textContent = "0 caracteres";
        quitarAdjunto();
        actualizarContadoresHistorial();
      } else {
        userEl.remove();
        if (assistantEl) assistantEl.remove();
        actualizarContadoresHistorial();
        mostrarError("validacion", "Streaming cancelado por el usuario.");
      }
    } else {
      if (!acumulado) {
        userEl.remove();
        if (assistantEl) assistantEl.remove();
        lastFailedPayload = retryContext;
        actualizarContadoresHistorial();
      }
      mostrarError("red", "Se perdió la conexión con el servidor durante el streaming.");
    }
  } finally {
    setLoading(false);
    abortController = null;
    promptInput.focus();
  }
}

/* ---------- Eventos ---------- */

form.addEventListener("submit", (e) => {
  e.preventDefault();
  enviarConsulta();
});

promptInput.addEventListener("input", () => {
  const len = promptInput.value.length;
  charCounter.textContent = `${len} ${len === 1 ? "caracter" : "caracteres"}`;
});

promptInput.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    if (!sendBtn.disabled) enviarConsulta();
  }
});

modeButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    modeButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentMode = btn.dataset.mode;
  });
});

chips.forEach((chip) => {
  chip.addEventListener("click", () => {
    if (promptInput.disabled) return;
    promptInput.value = chip.dataset.prompt;
    promptInput.dispatchEvent(new Event("input"));
    promptInput.focus();
  });
});

clearBtn.addEventListener("click", () => {
  promptInput.value = "";
  charCounter.textContent = "0 caracteres";
  quitarAdjunto();
  ocultarError();
  promptInput.focus();
});

newChatBtn.addEventListener("click", () => {
  if (abortController) abortController.abort();
  conversation = [];
  lastFailedPayload = null;
  guardarHistorial();
  renderizarHistorialCompleto();
  metaBar.classList.add("hidden");
  ocultarError();
  promptInput.focus();
});

cancelBtn.addEventListener("click", () => {
  if (abortController) abortController.abort();
});

retryBtn.addEventListener("click", () => {
  enviarConsulta(lastFailedPayload);
});

// Eventos de configuración avanzada
systemInput.addEventListener("input", actualizarBadgeAvanzado);
tempSlider.addEventListener("input", actualizarBadgeAvanzado);
tokensSlider.addEventListener("input", actualizarBadgeAvanzado);

clearSystemBtn.addEventListener("click", () => {
  systemInput.value = "";
  actualizarBadgeAvanzado();
  systemInput.focus();
});

presetChips.forEach((chip) => {
  chip.addEventListener("click", () => {
    if (systemInput.disabled) return;
    systemInput.value = chip.dataset.system;
    actualizarBadgeAvanzado();
  });
});

// Eventos de adjuntar archivo + drag & drop
attachBtn.addEventListener("click", () => fileInput.click());

fileInput.addEventListener("change", () => {
  if (fileInput.files && fileInput.files[0]) {
    cargarArchivo(fileInput.files[0]);
  }
});

removeAttachmentBtn.addEventListener("click", quitarAdjunto);

["dragenter", "dragover"].forEach((evt) => {
  inputWrapper.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!promptInput.disabled) inputWrapper.classList.add("drag-over");
  });
});

["dragleave", "drop"].forEach((evt) => {
  inputWrapper.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    inputWrapper.classList.remove("drag-over");
  });
});

inputWrapper.addEventListener("drop", (e) => {
  if (promptInput.disabled) return;
  const file = e.dataTransfer?.files?.[0];
  if (file) cargarArchivo(file);
});

dismissErrorBtn.addEventListener("click", ocultarError);

copyBtn.addEventListener("click", () => {
  const ultima = [...conversation].reverse().find((m) => m.role === "assistant" && m.content);
  if (ultima) copiarTexto(ultima.content, copyBtn);
});

// Delegación para botones "Copiar" en mensajes individuales y bloques de código
chatFeed.addEventListener("click", (e) => {
  const assistantCopy = e.target.closest(".assistant-copy-btn");
  if (assistantCopy) {
    copiarTexto(assistantCopy.dataset.raw || "", assistantCopy);
    return;
  }
  const codeCopy = e.target.closest(".code-copy-btn");
  if (codeCopy) {
    const codeEl = codeCopy.closest(".code-block")?.querySelector("pre code");
    if (codeEl) copiarTexto(codeEl.textContent || "", codeCopy);
  }
});

cargarHistorialGuardado();
renderizarHistorialCompleto();
actualizarBadgeAvanzado();
cargarConfig();
