# Chatbot IA multisitio

Servicio independiente en Python/FastAPI con LangGraph, Gemini con respaldo Gemini Flash-Lite y Groq, búsqueda RAG de documentación propia y búsqueda web actualizada. La misma API admite más de una web y separa el conocimiento de cada sitio.

## Estructura

```text
app/                 API, agente, herramientas y RAG
  api/               Endpoint de chat
  agents/            Grafo LangGraph, nodos, estado e instrucciones
  rag/               Carga, embeddings y almacén vectorial
  services/          Orquestación y proveedores de modelos
documents/
  vue-node/           Conocimiento reservado a la web Vue/Node
  python-site/        Conocimiento de Sur en Precios
examples/             Ejemplos de proxy Node/Vercel y cliente Python
tests/                Pruebas automatizadas
sites.json            IDs de sitio, orígenes permitidos y carpetas RAG
```

## Preparar el entorno local

Requiere Python 3.11 o superior. En PowerShell, desde esta carpeta:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --reload
```

La API queda en `http://127.0.0.1:8000`; `/docs` muestra su contrato y `/health` su estado. Completa `GEMINI_API_KEY`, `GROQ_API_KEY` (opcional) y `TAVILY_API_KEY` en `.env`. El orden ante errores es Gemini principal, Gemini Flash-Lite y Groq si configuraste su clave. La respuesta también cambia al siguiente modelo si el anterior devuelve texto vacío. Cada llamada a un proveedor tiene un timeout de 12 segundos; se hace un solo intento y luego se pasa al siguiente modelo. `GEMINI_FALLBACK_API_KEY` permite usar una clave distinta para Flash-Lite; para respaldo ante cuota agotada, debe pertenecer a otro proyecto de Google, porque las claves del mismo proyecto comparten cuota. Si se deja vacía, reutiliza `GEMINI_API_KEY`. Las claves deben permanecer en el backend, nunca en Vue ni en variables `VITE_*`.

## Probar el grafo en LangGraph Studio

La configuración local está en `langgraph.json`. Instala las herramientas de desarrollo con `python -m pip install -r requirements-dev.txt` y, desde la raíz de este proyecto con `.venv` activa, ejecuta `langgraph dev`. El servidor local informa la dirección de la API (`http://localhost:2024`) y un enlace de Studio para abrir en el navegador. Para abrir Studio inicia sesión en LangSmith y configura `LANGSMITH_API_KEY` en `.env`; el servicio y las llamadas al modelo corren localmente. Gemini es obligatoria; Flash-Lite es el primer respaldo y Groq es opcional como segundo respaldo.

El grafo de Studio usa el perfil `sur-en-precios` si existe en `sites.json`; en caso contrario toma el primer sitio. Puedes fijar otro perfil con `LANGGRAPH_STUDIO_SITE_ID`. En el panel Graph, prueba una entrada como `{"question":"¿Cómo funciona el sitio?","history":[]}`. Para continuar una conversación en el mismo thread de Studio, introduce la siguiente entrada con `question`; el grafo conserva hasta cinco intercambios durante esa ejecución local. Esta memoria de Studio y sus checkpoints no reemplazan la memoria temporal del servicio FastAPI.

El RAG usa `gemini-embedding-001` mediante la API de Gemini. Los documentos se convierten en vectores al crear o sincronizar el índice; cada consulta clasificada como conocimiento genera un vector de consulta para buscar los fragmentos relevantes. Las consultas generales y web no usan embeddings. Al cambiar desde el modelo local, Chroma crea una colección Gemini nueva y vuelve a indexar los documentos la primera vez que se consulta conocimiento. El nivel gratuito de Gemini tiene límites propios para este modelo; consulta los valores vigentes en AI Studio. En el nivel gratuito, Google puede usar las entradas para mejorar sus productos.

## Perfil de Sur en Precios

`sites.json` registra el ID `sur-en-precios`, el origen `https://surenprecios.unp.edu.ar` y la carpeta `documents/python-site/`. La guía y FAQ allí reflejan el texto de ayuda compartido para `https://surenprecios.unp.edu.ar/ayuda`. El servicio sirve el widget `frontend/` desde `/` y expone `/api/v1/public/chat` para ese sitio, con orígenes permitidos y límite de frecuencia. El código de la web Sur en Precios no está incluido aquí, por lo que instalar el widget dentro de esa página sigue pendiente.

Cada sitio puede declarar sus canales verificados en el campo `contact` de `sites.json` (`email`, `instagram`, `phone`, `hours`, `address` y `url`). El agente los ofrece cuando la documentación no alcanza para contestar; si el sitio no tiene ese bloque, no inventa datos de contacto.

Los documentos RAG deben respaldar las respuestas sobre el uso del sitio. Para precios actuales, el agente debe usar la búsqueda actualizada y sus fuentes; el texto estático de ayuda no es una base de cotizaciones en tiempo real. El perfil Vue/Node permanece como plantilla hasta recibir su documentación.

En la primera consulta de conocimiento sobre un sitio, el servicio prepara su índice bajo `var/chroma/`. Cuando agregas, editas o eliminas archivos `.md` o `.txt` del perfil, el servicio sincroniza los fragmentos con Chroma en la siguiente consulta documental; no hace falta borrar el índice ni reiniciar si ya está corriendo una versión con esta sincronización. En producción, publica los documentos junto con el código y asegúrate de que el servicio tenga la versión actualizada. Solo para una reconstrucción completa (por ejemplo, tras cambiar el modelo de embeddings o la métrica), detén el servicio, elimina únicamente `var/chroma/` y vuelve a iniciarlo; el índice se recrea en la próxima consulta documental. Monta un volumen persistente en producción; el almacén local no está pensado para múltiples réplicas.

## Solicitud, privacidad y controles

`POST /api/v1/chat` requiere `Authorization: Bearer <clave>` y recibe `message` con un `session_id` UUID opcional. La clave identifica el sistema y fija el `site_id` autorizado; el cliente no puede escoger otro sitio en el cuerpo. Configura `CHATBOT_CLIENT_KEYS_JSON` como un objeto JSON que asocie cada `site_id` con una clave distinta. Sin claves configuradas el endpoint de chat queda cerrado. Los visitantes no inician sesión: su navegador llama al backend del sitio, y ese backend llama a esta API con la clave privada. No incluyas la clave en el frontend. Se validan tamaño, origen, sitio y frecuencia por sistema autorizado.

### Memoria temporal de conversación

El chat mantiene memoria anónima de corto plazo en la RAM del proceso. Cada `session_id` conserva hasta 10 mensajes (cinco intercambios), aislados por sitio, y vence tras una hora de inactividad. El primer `POST` puede omitir `session_id`; la respuesta devuelve el UUID para enviarlo en los siguientes mensajes. Para iniciar otra conversación, omite el ID o genera uno nuevo. El backend de la web puede borrar la memoria con `DELETE /api/chat?session_id=<UUID>`, que llama de forma autenticada a `DELETE /api/v1/chat/{session_id}`.

La memoria no es permanente ni se comparte entre procesos: se pierde al reiniciar o desplegar, y puede no estar disponible si el hosting ejecuta varias instancias. El identificador no autentica al visitante y no debe usarse para datos privados. El contenido enviado al agente también se transmite al proveedor LLM elegido para responder. Ajusta `CONVERSATION_TTL_SECONDS`, `CONVERSATION_MAX_MESSAGES` y `CONVERSATION_MAX_SESSIONS` según el entorno.

## Integrar

- Vue/Node/Vercel: adapta `examples/node-vercel/api/chat.js` como proxy desde la función Node y configura `CHATBOT_SERVICE_URL` y `CHATBOT_API_KEY` en el backend. La clave debe estar mapeada a `vue-node` en el servicio.
- Widget público de Sur en Precios: carga los recursos de `frontend/` en la web y usa `/api/v1/public/chat`; el servicio fija el sitio a `sur-en-precios`, valida el origen y limita consultas por IP. Para usar la API privada desde el backend Python, adapta `examples/python-client/fastapi_router.py` y configura `CHATBOT_SERVICE_URL` y `CHATBOT_API_KEY` en el servidor de Sur.

Estos ejemplos son patrones y aún no están conectados al código del sitio.

## Pruebas y despliegue

```powershell
python -m pytest
```

Las pruebas no llaman a servicios externos. Genera una clave diferente por sistema con `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Guarda las claves solo en los gestores de secretos de cada servidor. En el servicio configura, por ejemplo, `CHATBOT_CLIENT_KEYS_JSON={"sur-en-precios":"<clave-sur>","vue-node":"<clave-vue>"}`; en cada backend del sitio, `CHATBOT_API_KEY` debe coincidir con su valor. En producción habilita HTTPS, declara los orígenes públicos reales, limita gasto/cuotas de Gemini, Groq y Tavily, y monta almacenamiento persistente para `var/`. El almacén Chroma local está pensado para una sola réplica; para escalar a varias usa un almacén vectorial externo compartido.
