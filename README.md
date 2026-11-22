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

La API queda en `http://127.0.0.1:8000`; `/docs` muestra el contrato y `/health` el estado. Configura `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` y `TAVILY_API_KEY` en `.env`. Gemini es el proveedor principal, DeepSeek es el respaldo y Tavily proporciona búsqueda web. El RAG usa embeddings multilingües locales y crea el índice en `var/chroma/`.

## Agregar documentación por sitio

El RAG solo lee archivos `.md` y `.txt` de la carpeta asignada a cada sitio en `sites.json`. Mantén el contenido separado: `documents/vue-node/` para el perfil Vue/Node y `documents/python-site/` para el perfil Python. Agrega allí información respaldada por la documentación o el funcionamiento verificado del sitio.

## API y autenticación entre servicios

`POST /api/v1/chat` requiere `Authorization: Bearer <clave>` y recibe `message` y un `session_id` UUID opcional. La clave determina el `site_id` autorizado; el cliente no puede escoger otro sitio en el cuerpo. Configura `CHATBOT_CLIENT_KEYS_JSON` como un objeto JSON que asocie cada `site_id` con una clave única. Sin claves configuradas, el endpoint de chat queda cerrado.

Los visitantes pueden usar el chat sin iniciar sesión. El navegador llama a una ruta del backend de su web, y ese backend llama a esta API con su clave privada. Nunca incluyas la clave en el frontend. La API valida mensaje, origen, sitio y frecuencia por cliente. No conserva historial de conversaciones.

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
