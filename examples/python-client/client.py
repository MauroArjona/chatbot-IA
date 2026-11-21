import os

import httpx


async def ask_chatbot(message: str, session_id: str | None = None) -> dict:
    headers = {}
    if os.getenv("CHATBOT_PROXY_SECRET"):
        headers["X-Chatbot-Proxy-Secret"] = os.environ["CHATBOT_PROXY_SECRET"]
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post(
            f"{os.environ['CHATBOT_SERVICE_URL']}/api/v1/chat",
            json={"site_id": "python-site", "message": message, "session_id": session_id},
            headers=headers,
        )
        response.raise_for_status()
        return response.json()
