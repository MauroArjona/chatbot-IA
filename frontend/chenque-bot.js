(() => {
  "use strict";

  const defaults = {
    apiUrl: "/api/chat",
    name: "Chenque Bot",
    subtitle: "Asistente de Sur en Precios",
    iconUrl: "",
    accentColor: "#17645d",
    welcomeMessage: "¡Hola! Soy Chenque Bot. Puedo orientarte sobre cómo usar Sur en Precios, sus herramientas y dónde encontrar sus funciones.",
    quickReplies: [
      "¿Cómo busco un producto?",
      "¿Cómo creo una canasta?",
      "¿Qué hace el optimizador?"
    ],
    maxMessageLength: 4000,
    requestTimeoutMs: 60000
  };
  const config = { ...defaults, ...(window.CHENQUE_BOT_CONFIG || {}) };
  const sessionStorageKey = "chenqueBotSessionId";

  const elements = {
    launcher: document.getElementById("chenqueBotLauncher"),
    modal: document.getElementById("chenqueBotModal"),
    title: document.getElementById("chenqueBotTitle"),
    subtitle: document.getElementById("chenqueBotSubtitle"),
    avatar: document.getElementById("chenqueBotAvatar"),
    messages: document.getElementById("chenqueBotMessages"),
    suggestions: document.getElementById("chenqueBotSuggestions"),
    status: document.getElementById("chenqueBotStatus"),
    form: document.getElementById("chenqueBotForm"),
    input: document.getElementById("chenqueBotInput"),
    send: document.getElementById("chenqueBotSend"),
    newConversation: document.getElementById("chenqueNewConversation")
  };

  const chatModal = new bootstrap.Modal(elements.modal, {
    backdrop: false,
    keyboard: true,
    focus: true
  });
  let sessionId = readSessionId();
  let pending = false;

  applyConfiguration();
  addWelcomeMessage();
  renderSuggestions();

  elements.launcher.addEventListener("click", () => chatModal.show());
  elements.modal.addEventListener("shown.bs.modal", () => {
    elements.launcher.setAttribute("aria-expanded", "true");
    elements.launcher.setAttribute("aria-label", "Cerrar Chenque Bot");
    elements.input.focus();
  });
  elements.modal.addEventListener("hidden.bs.modal", () => {
    elements.launcher.setAttribute("aria-expanded", "false");
    elements.launcher.setAttribute("aria-label", `Abrir ${config.name}`);
    elements.launcher.focus();
  });
  elements.form.addEventListener("submit", onSubmit);
  elements.input.addEventListener("input", resizeInput);
  elements.input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      elements.form.requestSubmit();
    }
  });
  elements.newConversation.addEventListener("click", startNewConversation);

  function applyConfiguration() {
    document.documentElement.style.setProperty("--chenque-accent", config.accentColor);
    document.documentElement.style.setProperty("--chenque-accent-hover", darkenColor(config.accentColor));
    elements.title.textContent = config.name;
    elements.subtitle.textContent = config.subtitle;
    elements.launcher.setAttribute("aria-label", `Abrir ${config.name}`);
    elements.launcher.querySelector(".visually-hidden").textContent = `Abrir ${config.name}`;
    renderLauncherIcon();
    renderAvatar();
  }

  function renderLauncherIcon() {
    const container = elements.launcher.querySelector(".chenque-launcher-icon");
    const iconUrl = safeHttpUrl(config.iconUrl);
    if (!iconUrl) {
      container.append(createChatIcon());
      return;
    }
    const image = document.createElement("img");
    image.src = iconUrl;
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    image.addEventListener("error", () => {
      image.remove();
      container.append(createChatIcon());
    }, { once: true });
    container.append(image);
  }

  function renderAvatar() {
    const iconUrl = safeHttpUrl(config.iconUrl);
    if (!iconUrl) {
      elements.avatar.append(createChatIcon());
      return;
    }
    const image = document.createElement("img");
    image.src = iconUrl;
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    image.addEventListener("error", () => {
      image.remove();
      elements.avatar.append(createChatIcon());
    }, { once: true });
    elements.avatar.append(image);
  }

  function createChatIcon() {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const bubble = document.createElementNS("http://www.w3.org/2000/svg", "path");
    bubble.setAttribute("d", "M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-5.5A7.5 7.5 0 1 1 20 11.5Z");
    const dots = document.createElementNS("http://www.w3.org/2000/svg", "path");
    dots.setAttribute("d", "M8 11.5h.01M12 11.5h.01M16 11.5h.01");
    svg.append(bubble, dots);
    return svg;
  }

  async function onSubmit(event) {
    event.preventDefault();
    const message = elements.input.value.trim();
    if (!message || pending) return;

    addMessage("user", message);
    elements.input.value = "";
    resizeInput();
    elements.suggestions.replaceChildren();
    setPending(true);
    const typing = addTypingIndicator();
    setStatus("Chenque Bot está preparando una respuesta.");

    try {
      const response = await fetchWithTimeout(config.apiUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, session_id: sessionId })
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorMessage(response.status));
      if (typeof payload.answer !== "string") throw new Error("No pude leer la respuesta. Probá de nuevo.");

      if (typeof payload.session_id === "string") {
        sessionId = payload.session_id;
        saveSessionId(sessionId);
      }
      typing.remove();
      addMessage("assistant", payload.answer, Array.isArray(payload.sources) ? payload.sources : []);
      setStatus("Respuesta recibida.");
    } catch (error) {
      typing.remove();
      const wasAborted = error?.name === "AbortError"
        || error?.message?.includes("signal is aborted");
      addMessage("assistant", wasAborted
        ? "La consulta está tardando más de lo esperado. Esperá un momento y probá de nuevo."
        : error.message || "No pude conectarme ahora. Probá de nuevo en unos minutos.");
      setStatus("No se pudo completar la consulta.");
    } finally {
      setPending(false);
      elements.input.focus();
    }
  }

  function addWelcomeMessage() {
    addMessage("assistant", config.welcomeMessage);
  }

  function addMessage(role, text, sources = []) {
    const message = document.createElement("article");
    message.className = `chenque-message chenque-message--${role}`;

    const bubble = document.createElement("div");
    bubble.className = "chenque-bubble";
    appendSafeFormattedText(bubble, text);
    message.append(bubble);

    const sourceTitles = {
      "faq.md": "Preguntas frecuentes",
      "manual.md": "Manual de usuario"
    };
    const seenSources = new Set();
    const safeSources = sources
      .filter((source) => source && typeof source.title === "string")
      .map((source) => {
        const filename = source.title.split(/[\\/]/).pop().toLowerCase();
        return { ...source, title: sourceTitles[filename] || source.title };
      })
      .filter((source) => {
        const key = `${source.type || ""}\u0000${source.title}\u0000${source.url || ""}`;
        if (seenSources.has(key)) return false;
        seenSources.add(key);
        return true;
      })
      .slice(0, 5);
    if (safeSources.length) {
      const sourceList = document.createElement("div");
      sourceList.className = "chenque-sources";
      safeSources.forEach((source) => {
        const url = safeHttpUrl(source.url);
        const item = url ? document.createElement("a") : document.createElement("span");
        item.className = "chenque-source";
        item.textContent = source.title;
        if (url) {
          item.href = url;
          item.target = "_blank";
          item.rel = "noopener noreferrer";
        }
        sourceList.append(item);
      });
      message.append(sourceList);
    }

    elements.messages.append(message);
    scrollToLatest();
    return message;
  }

  function appendSafeFormattedText(container, text) {
    const lines = String(text).split("\n");
    lines.forEach((line, index) => {
      if (index > 0) container.append(document.createElement("br"));
      appendInlineTokens(container, line);
    });
  }

  function appendInlineTokens(container, text) {
    const tokenPattern = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*(.+?)\*\*/g;
    let cursor = 0;
    for (const match of text.matchAll(tokenPattern)) {
      container.append(document.createTextNode(text.slice(cursor, match.index)));
      if (match[1]) {
        const url = safeHttpUrl(match[2]);
        if (url) {
          const link = document.createElement("a");
          link.href = url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = match[1];
          container.append(link);
        } else {
          container.append(document.createTextNode(match[0]));
        }
      } else {
        const strong = document.createElement("strong");
        strong.textContent = match[3];
        container.append(strong);
      }
      cursor = match.index + match[0].length;
    }
    container.append(document.createTextNode(text.slice(cursor)));
  }

  function renderSuggestions() {
    if (!Array.isArray(config.quickReplies)) return;
    config.quickReplies.slice(0, 4).forEach((suggestion) => {
      if (typeof suggestion !== "string") return;
      const button = document.createElement("button");
      button.className = "chenque-suggestion";
      button.type = "button";
      button.textContent = suggestion;
      button.addEventListener("click", () => {
        if (pending) return;
        elements.input.value = suggestion;
        elements.form.requestSubmit();
      });
      elements.suggestions.append(button);
    });
  }

  function addTypingIndicator() {
    const message = document.createElement("article");
    message.className = "chenque-message chenque-message--assistant";
    const bubble = document.createElement("div");
    bubble.className = "chenque-bubble chenque-typing";
    bubble.setAttribute("aria-label", "Escribiendo");
    for (let index = 0; index < 3; index += 1) bubble.append(document.createElement("span"));
    message.append(bubble);
    elements.messages.append(message);
    scrollToLatest();
    return message;
  }

  async function startNewConversation() {
    if (pending) return;
    if (sessionId) {
      try {
        const url = new URL(config.apiUrl, window.location.href);
        url.searchParams.set("session_id", sessionId);
        await fetchWithTimeout(url.toString(), {
          method: "DELETE",
          credentials: "same-origin"
        }, 10000);
      } catch {
        // A new local thread can still start; the old server-side session expires by TTL.
      }
    }
    sessionId = null;
    sessionStorage.removeItem(sessionStorageKey);
    elements.messages.replaceChildren();
    elements.suggestions.replaceChildren();
    addWelcomeMessage();
    renderSuggestions();
    setStatus("Conversación nueva.");
    elements.input.focus();
  }

  function setPending(value) {
    pending = value;
    elements.send.disabled = value;
    elements.input.disabled = value;
    elements.newConversation.disabled = value;
  }

  function resizeInput() {
    elements.input.style.height = "auto";
    elements.input.style.height = `${Math.min(elements.input.scrollHeight, 112)}px`;
  }

  function scrollToLatest() {
    requestAnimationFrame(() => {
      elements.messages.scrollTop = elements.messages.scrollHeight;
    });
  }

  function setStatus(text) {
    elements.status.textContent = text;
  }

  function readSessionId() {
    try { return sessionStorage.getItem(sessionStorageKey); } catch { return null; }
  }

  function saveSessionId(value) {
    try { sessionStorage.setItem(sessionStorageKey, value); } catch { /* Private browsing may disable storage. */ }
  }

  function safeHttpUrl(value) {
    if (typeof value !== "string" || !value.trim()) return null;
    try {
      const url = new URL(value, window.location.href);
      return ["http:", "https:"].includes(url.protocol) ? url.href : null;
    } catch {
      return null;
    }
  }

  function errorMessage(status) {
    if (status === 429) return "Recibí demasiadas consultas en poco tiempo. Esperá un momento y probá de nuevo.";
    if (status === 502 || status === 503 || status === 504) return "El asistente no está disponible ahora. Probá de nuevo en unos minutos.";
    return "No pude enviar la consulta. Revisá tu conexión y probá de nuevo.";
  }

  async function fetchWithTimeout(url, options, timeoutMs = config.requestTimeoutMs) {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function darkenColor(color) {
    if (!/^#[0-9a-f]{6}$/i.test(color)) return "#104c47";
    const number = Number.parseInt(color.slice(1), 16);
    const red = Math.max(0, ((number >> 16) & 255) - 20);
    const green = Math.max(0, ((number >> 8) & 255) - 20);
    const blue = Math.max(0, (number & 255) - 20);
    return `#${[red, green, blue].map((channel) => channel.toString(16).padStart(2, "0")).join("")}`;
  }
})();
