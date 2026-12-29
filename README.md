# Chatbot IA multisitio

Servicio independiente Python/FastAPI con LangGraph, Gemini con respaldo DeepSeek, RAG de documentación propia y búsqueda web. Cada sitio tiene un perfil y una carpeta documental independiente.

## Estructura

```text
app/                 API, agente, herramientas y RAG
documents/
  vue-node/           Documentación de la web Vue/Node
  python-site/        Documentación de la web Python
examples/             Clientes de ejemplo para Node/Vercel y Python/FastAPI
tests/                Pruebas automatizadas
sites.json            Sitios, orígenes permitidos y carpetas RAG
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

La API queda en `http://127.0.0.1:8000`; `/docs` muestra el contrato y `/health` el estado. Configura `GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEY` (opcional), `DEEPSEEK_API_KEY` y `TAVILY_API_KEY` en `.env`. El orden es Gemini principal, Gemini Flash-Lite y DeepSeek si configuraste su clave. La clave opcional `GEMINI_FALLBACK_API_KEY` debe pertenecer a otro proyecto de Google si se usa como respaldo ante cuota agotada; de lo contrario, se reutiliza `GEMINI_API_KEY`. Las cuotas de Gemini se comparten entre claves del mismo proyecto. Tavily proporciona búsqueda web y el RAG usa embeddings multilingües locales.

Para Panalera Gianluca, configura `PANALERA_API_BASE_URL` con la URL base del backend de la tienda. El agente consulta `GET /v1/products` desde el servidor, por lo que la URL no lleva credenciales de Supabase al navegador. El endpoint público `POST /api/v1/public/chat` responde además con `products`, `add_to_cart` y `requested_quantity` para que el widget muestre coincidencias y confirme la acción.

Al agregar, editar o eliminar archivos `.md` o `.txt` de un sitio, la siguiente consulta que busque en la documentación sincroniza el índice automáticamente. En producción, despliega también los documentos junto con el código. Para una reconstrucción completa (por ejemplo, tras cambiar la métrica o el modelo de embeddings), detén el servicio, elimina únicamente `var/chroma/` y vuelve a iniciarlo; el índice se crea de nuevo con la próxima consulta documental.

## Probar el grafo en LangGraph Studio

Instala las herramientas de desarrollo con `python -m pip install -r requirements-dev.txt` y, desde la raíz del proyecto con el entorno virtual activo, ejecuta `langgraph dev`. El servidor muestra la dirección local y el enlace de Studio. Configura `LANGSMITH_API_KEY` en `.env` si Studio pide iniciar sesión. Se usa el perfil indicado por `LANGGRAPH_STUDIO_SITE_ID`; si queda vacío, se toma el primer sitio de `sites.json`. Para probar el chat, usa una entrada como `{"question":"¿Cómo funciona el sitio?","history":[]}`. En el mismo thread de Studio se conservan hasta cinco intercambios de la conversación.

## Agregar documentación por sitio

El RAG solo lee archivos `.md` y `.txt` de la carpeta asignada a cada sitio en `sites.json`. Mantén el contenido separado: `documents/vue-node/` para el perfil Vue/Node y `documents/python-site/` para el perfil Python. Agrega allí información respaldada por la documentación o el funcionamiento verificado del sitio.

## API y autenticación entre servicios

`POST /api/v1/chat` requiere `Authorization: Bearer <clave>` y recibe `message` y un `session_id` UUID opcional. La clave determina el `site_id` autorizado; el cliente no puede escoger otro sitio en el cuerpo. Configura `CHATBOT_CLIENT_KEYS_JSON` como un objeto JSON que asocie cada `site_id` con una clave única. Sin claves configuradas, el endpoint de chat queda cerrado.

Los visitantes pueden usar el chat sin iniciar sesión. El navegador llama a una ruta del backend de su web, y ese backend llama a esta API con su clave privada. Nunca incluyas la clave en el frontend. La API valida mensaje, origen, sitio y frecuencia por cliente.

### Memoria temporal de conversación

El chat mantiene memoria anónima de corto plazo en la RAM del proceso. Cada `session_id` conserva hasta 10 mensajes (cinco intercambios), aislados por sitio, y vence tras una hora de inactividad. El primer `POST` puede omitir `session_id`; la respuesta devuelve el UUID para enviarlo en los siguientes mensajes. Para iniciar otra conversación, omite el ID o genera uno nuevo. El backend de la web puede borrar la memoria con `DELETE /api/chat?session_id=<UUID>`, que llama de forma autenticada a `DELETE /api/v1/chat/{session_id}`.

La memoria no es permanente ni se comparte entre procesos: se pierde al reiniciar o desplegar, y puede no estar disponible si el hosting ejecuta varias instancias. El identificador no autentica al visitante y no debe usarse para datos privados. El contenido enviado al agente también se transmite al proveedor LLM elegido para responder. Ajusta `CONVERSATION_TTL_SECONDS`, `CONVERSATION_MAX_MESSAGES` y `CONVERSATION_MAX_SESSIONS` según el entorno.

## Integrar

- Vue/Node/Vercel: adapta `examples/node-vercel/api/chat.js` como proxy del backend. Configura `CHATBOT_SERVICE_URL` y `CHATBOT_API_KEY` en el servidor; la clave debe estar asociada a `vue-node`.
- Python/FastAPI: adapta `examples/python-client/fastapi_router.py` como ruta del backend de la web. Configura `CHATBOT_SERVICE_URL` y `CHATBOT_API_KEY`; la clave debe estar asociada a `python-site`. Para otro framework Python, adapta la llamada de `examples/python-client/client.py`.

Los ejemplos son patrones y no están conectados a los repositorios de las webs.

## Claves y despliegue

Genera una clave distinta por sistema con `python -c "import secrets; print(secrets.token_urlsafe(32))"`. En el servicio configura `CHATBOT_CLIENT_KEYS_JSON={"vue-node":"<clave-vue>","python-site":"<clave-python>"}`. En el backend de cada web, `CHATBOT_API_KEY` debe coincidir con la clave asociada a su sitio. Guarda todos los secretos en las variables protegidas de cada servidor, nunca en GitHub.

Despliega el servicio ASGI detrás de HTTPS, configura los dominios reales, límites de uso y gasto de los proveedores y almacenamiento persistente para `var/`. El almacén Chroma local está pensado para una sola réplica; para varias réplicas usa un almacén vectorial externo compartido.

## Pruebas

```powershell
python -m pytest
```

Las pruebas están preparadas para ejecutarse sin llamar a los proveedores externos.
