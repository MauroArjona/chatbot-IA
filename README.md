# Chatbot IA multisitio

Agente independiente Python/FastAPI con LangGraph, RAG y búsqueda web. Está separado de las dos webs: la de Vue/Node lo llama desde su backend Vercel y la de Python desde su propio backend. Ninguna integración presupone funciones del producto; el contenido específico queda pendiente de revisar los repositorios.

## Estructura

```text
chatbot-ai/
  app/
    main.py
    api/chat.py
    agents/{graph,state,nodes,prompts}.py
    tools/{web_search,knowledge_search}.py
    rag/{document_loader,embeddings,vector_store}.py
    services/chat_service.py
  documents/
    manual.md
    faq.md
    vue-node/
    python-site/
  requirements.txt
  .env.example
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

La API queda en `http://127.0.0.1:8000`; `/docs` muestra su contrato y `/health` su estado. Abre `.env` y completa `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` y `TAVILY_API_KEY`. Gemini es el principal; DeepSeek se usa como respaldo cuando falla una llamada de Gemini. Las claves nunca van en Vue ni en variables `VITE_*`.

El RAG usa embeddings multilingües locales para que siga encontrando documentación aunque Gemini alcance su cuota. La primera consulta documental descarga el modelo de embeddings (aprox. 220 MB); queda en caché bajo `var/embeddings/`.

## Agregar conocimiento verificado

`documents/manual.md` y `documents/faq.md` son plantillas, no descripciones de funcionalidades reales. El RAG de cada sitio solo lee `.md` y `.txt` dentro de su propia carpeta (`documents/vue-node/` o `documents/python-site/`). Agrega allí instrucciones verificadas después de revisar cada web. `sites.json` asigna los orígenes y documentos permitidos a cada `site_id`.

En la primera consulta sobre un sitio, el servicio prepara su índice dentro de `var/chroma/`. Para reconstruirlos, elimina ese directorio de datos y reinicia. En producción monta un volumen persistente; el almacén local no está pensado para múltiples réplicas.

## Solicitud y controles

`POST /api/v1/chat` recibe `site_id`, `message` y un `session_id` UUID opcional. El visitante no inicia sesión. Si `CHATBOT_PROXY_SECRET` está configurado, el backend de la web debe enviarlo en `X-Chatbot-Proxy-Secret`; la clave nunca se incluye en el frontend. Se validan tamaño, origen, sitio y límite de frecuencia por IP. Los backends que reenvíen IP deben usar un encabezado saneado por su plataforma. El servicio no conserva historial: `session_id` solo identifica la conversación en la respuesta.

## Integrar

- Vue/Node/Vercel: usa `examples/node-vercel/api/chat.js` como patrón de proxy desde tu función Node. Configura `CHATBOT_SERVICE_URL` y `CHATBOT_PROXY_SECRET` en variables de entorno del backend.
- Web Python: adapta `examples/python-client/client.py` dentro de tu backend y configura las mismas variables de entorno.

Los ejemplos no están conectados a tus repositorios ni conocen sus rutas; se ajustan cuando estén disponibles.

## Pruebas y despliegue

```powershell
python -m pytest
```

Las pruebas no llaman a servicios externos; validan API, límites básicos, aislamiento de documentos y compilación del grafo. Para producción despliega esta carpeta como servicio ASGI Python independiente, define ambas claves de modelos, la clave de Tavily y un `CHATBOT_PROXY_SECRET` aleatorio en el proveedor, habilita HTTPS, configura los dominios reales en `sites.json`, limita gasto/cuotas del proveedor y monta almacenamiento persistente para `var/`.
