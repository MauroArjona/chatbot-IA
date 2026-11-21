# Chatbot IA multisitio

Servicio independiente en Python/FastAPI con LangGraph, Gemini con respaldo DeepSeek, búsqueda RAG de documentación propia y búsqueda web actualizada. La misma API admite más de una web y separa el conocimiento de cada sitio.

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

La API queda en `http://127.0.0.1:8000`; `/docs` muestra su contrato y `/health` su estado. Completa `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` y `TAVILY_API_KEY` en `.env`. Gemini es el principal y DeepSeek el respaldo. Las claves deben permanecer en el backend, nunca en Vue ni en variables `VITE_*`.

El RAG usa embeddings multilingües locales. La primera consulta documental descarga el modelo de embeddings (aprox. 220 MB); queda en caché bajo `var/embeddings/`.

## Perfil de Sur en Precios

`sites.json` registra el ID `sur-en-precios`, el origen `https://surenprecios.unp.edu.ar` y la carpeta `documents/python-site/`. La guía y FAQ allí reflejan el texto de ayuda compartido para `https://surenprecios.unp.edu.ar/ayuda`. Aún deben contrastarse con el código y el comportamiento del sitio; el repositorio de la web no está incluido aquí, así que la integración de la interfaz sigue pendiente.

Los documentos RAG deben respaldar las respuestas sobre el uso del sitio. Para precios actuales, el agente debe usar la búsqueda actualizada y sus fuentes; el texto estático de ayuda no es una base de cotizaciones en tiempo real. El perfil Vue/Node permanece como plantilla hasta recibir su documentación.

En la primera consulta sobre un sitio, el servicio prepara su índice bajo `var/chroma/`. Para reconstruirlo elimina ese directorio de datos y reinicia. En producción monta un volumen persistente; el almacén local no está pensado para múltiples réplicas.

## Solicitud, privacidad y controles

`POST /api/v1/chat` recibe `site_id`, `message` y un `session_id` UUID opcional. El visitante no inicia sesión. Si `CHATBOT_PROXY_SECRET` está configurado, el backend de la web debe enviarlo en `X-Chatbot-Proxy-Secret`; esa clave nunca se incluye en el frontend. Se validan tamaño, origen, sitio y límite de frecuencia por IP. El servicio no conserva historial: `session_id` solo identifica la conversación en la respuesta.

## Integrar

- Vue/Node/Vercel: adapta `examples/node-vercel/api/chat.js` como proxy desde la función Node y configura `CHATBOT_SERVICE_URL` y `CHATBOT_PROXY_SECRET` en el backend.
- Sur en Precios/Python: adapta `examples/python-client/client.py` dentro del backend Python y configura las mismas variables de entorno.

Estos ejemplos son patrones y aún no están conectados al código del sitio.

## Pruebas y despliegue

```powershell
python -m pytest
```

Las pruebas no llaman a servicios externos. Para producción despliega el servicio ASGI, configura claves y `CHATBOT_PROXY_SECRET` en el proveedor, habilita HTTPS, declara los orígenes públicos reales, limita gasto/cuotas y monta almacenamiento persistente para `var/`.
