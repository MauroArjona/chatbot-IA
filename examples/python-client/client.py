import os

import httpx


async def ask_chatbot(message: str, session_id: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {os.environ['CHATBOT_API_KEY']}"}
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post(
            f"{os.environ['CHATBOT_SERVICE_URL']}/api/v1/chat",
            json={"message": message.strip(), "session_id": session_id},
            headers=headers,
        )
        response.raise_for_status()
        return response.json()
