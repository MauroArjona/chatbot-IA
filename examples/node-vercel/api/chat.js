// Ejemplo de proxy Vercel. Configurar CHATBOT_SERVICE_URL y CHATBOT_PROXY_SECRET en el backend.
export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Method not allowed" });
  const { message, session_id } = req.body ?? {};
  if (typeof message !== "string" || !message.trim() || message.length > 4000) {
    return res.status(400).json({ error: "Invalid message" });
  }
  try {
    const upstream = await fetch(`${process.env.CHATBOT_SERVICE_URL}/api/v1/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(process.env.CHATBOT_PROXY_SECRET ? { "X-Chatbot-Proxy-Secret": process.env.CHATBOT_PROXY_SECRET } : {}),
        ...(req.headers["x-forwarded-for"] ? { "X-Forwarded-For": req.headers["x-forwarded-for"] } : {}),
      },
      body: JSON.stringify({ site_id: "vue-node", message: message.trim(), session_id }),
      signal: AbortSignal.timeout(25000),
    });
    return res.status(upstream.status).json(await upstream.json());
  } catch {
    return res.status(502).json({ error: "Chat service unavailable" });
  }
}
