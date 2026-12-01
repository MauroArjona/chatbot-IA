# Chenque Bot · interfaz web

Widget de chat independiente hecho con HTML, CSS, JavaScript y Bootstrap 5.3.9. Incluye un lanzador circular en la esquina inferior derecha, una ventana flotante adaptable a móvil, respuestas sugeridas, estado de escritura, enlaces de fuentes y memoria de sesión del navegador.

## Usar la versión de Render

La aplicación FastAPI sirve esta interfaz en `/` y la conecta a `POST /api/v1/public/chat` y `DELETE /api/v1/public/chat?session_id=<UUID>`. Una vez desplegados estos cambios, abre <https://chatbot-ia-9cei.onrender.com/> para usarla. El navegador no necesita ni recibe una API key.

La ruta pública queda fija al sitio `sur-en-precios`, valida que el origen esté en `sites.json` y aplica el límite de solicitudes por IP. La ruta de integración privada `/api/v1/chat` sigue requiriendo Bearer y conserva su mapeo por sitio. Por eso el 503 `No chatbot clients are configured` de la ruta privada no es el endpoint del widget. La respuesta de la IA igualmente requiere que las claves del proveedor (Gemini y, si corresponde, sus respaldos) estén configuradas en Render.

El archivo `dev_server.py` es únicamente una vista y proxy de desarrollo local; no hace falta iniciarlo para usar la versión servida por Render.

## Configuración

En `index.html`, antes de cargar `chenque-bot.js`, configura `window.CHENQUE_BOT_CONFIG`:

```html
<script>
  window.CHENQUE_BOT_CONFIG = {
    apiUrl: "https://chatbot-ia-9cei.onrender.com/api/v1/public/chat",
    name: "Chenque Bot",
    subtitle: "Asistente de Sur en Precios",
    iconUrl: "/static/img/chakana.svg",
    accentColor: "#17645d",
    welcomeMessage: "¡Hola! ¿En qué puedo orientarte?",
    quickReplies: [
      "¿Cómo busco un producto?",
      "¿Cómo creo una canasta?",
      "¿Qué hace el optimizador?"
    ]
  };
</script>
<link rel="stylesheet" href="https://chatbot-ia-9cei.onrender.com/chenque-bot.css">
<script src="https://chatbot-ia-9cei.onrender.com/chenque-bot.js" defer></script>
```

`iconUrl` acepta una imagen servida por el mismo sitio o una URL HTTP/HTTPS; si queda vacío se muestra el ícono de chat incluido. `accentColor` acepta un color hexadecimal `#RRGGBB`. La ventana envía `{ message, session_id }` a `apiUrl`; el proxy responde con `answer`, `sources` y `session_id`. La clave del chatbot no forma parte de esta configuración.

## Integración en la página existente

1. Copia `chenque-bot.css` y `chenque-bot.js` a una carpeta de recursos públicos del sitio.
2. Carga Bootstrap 5.3.9 CSS y bundle JS, según la [guía oficial](https://getbootstrap.com/docs/5.3/getting-started/introduction/).
3. Copia los elementos del botón y del panel del `body` de `index.html` a la plantilla principal de la web.
4. Define `window.CHENQUE_BOT_CONFIG` antes de cargar el script, ajustando `iconUrl`, nombre, color y la ruta del proxy.
5. Implementa la ruta proxy en el backend del sitio usando los ejemplos de Node/Vercel o FastAPI. Conserva allí las claves y agrega el rate limit público del sitio.

La sesión se conserva en `sessionStorage` y se envía como UUID al proxy. Al usar **Nueva conversación**, el widget intenta borrar la memoria temporal del servidor mediante `DELETE`; si el proxy no responde, abre una sesión nueva local y la memoria anterior vence según el TTL del chatbot.
