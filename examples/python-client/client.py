import asyncio
import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv


load_dotenv(Path(__file__).with_name(".env"))


async def ask_chatbot(message: str, session_id: str | None = None) -> dict:
    service_url = os.getenv("CHATBOT_SERVICE_URL", "").rstrip("/")
    api_key = os.getenv("CHATBOT_API_KEY", "")
    if not service_url or not api_key:
        raise RuntimeError("Configura CHATBOT_SERVICE_URL y CHATBOT_API_KEY en examples/python-client/.env")

    headers = {"Authorization": f"Bearer {api_key}"}
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            f"{service_url}/api/v1/chat",
            json={"message": message.strip(), "session_id": session_id},
            headers=headers,
        )
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        raise SystemExit('Uso: python client.py "¿Cómo busco un producto?"')
    try:
        result = asyncio.run(ask_chatbot(message))
    except (httpx.HTTPError, RuntimeError) as exc:
        raise SystemExit(f"No se pudo consultar el chatbot: {exc}") from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))
