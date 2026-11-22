// Ejemplo de proxy Vercel. Configurar CHATBOT_SERVICE_URL y CHATBOT_API_KEY como secretos del backend.
export default async function handler(req, res) {
  if (req.method === "DELETE") {
    const sessionId = req.query?.session_id;
    if (typeof sessionId !== "string" || !/^[0-9a-f-]{36}$/i.test(sessionId)) {
      return res.status(400).json({ error: "Invalid session_id" });
    }
    try {
      if (!process.env.CHATBOT_SERVICE_URL || !process.env.CHATBOT_API_KEY) {
        return res.status(503).json({ error: "Chat service is not configured" });
      }
      const upstream = await fetch(`${process.env.CHATBOT_SERVICE_URL}/api/v1/chat/${sessionId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${process.env.CHATBOT_API_KEY}` },
        signal: AbortSignal.timeout(10000),
      });
      return res.status(upstream.status).end();
    } catch {
      return res.status(502).json({ error: "Chat service unavailable" });
    }
  }
  if (req.method !== "POST") return res.status(405).json({ error: "Method not allowed" });
  const { message, session_id } = req.body ?? {};
  if (typeof message !== "string" || !message.trim() || message.length > 4000) {
    return res.status(400).json({ error: "Invalid message" });
  }
  try {
    if (!process.env.CHATBOT_SERVICE_URL || !process.env.CHATBOT_API_KEY) {
      return res.status(503).json({ error: "Chat service is not configured" });
    }
    const upstream = await fetch(`${process.env.CHATBOT_SERVICE_URL}/api/v1/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${process.env.CHATBOT_API_KEY}`,
      },
      // The API key determines the authorized site; the browser cannot select another site_id.
      body: JSON.stringify({ message: message.trim(), session_id }),
      signal: AbortSignal.timeout(25000),
    });
    return res.status(upstream.status).json(await upstream.json());
  } catch {
    return res.status(502).json({ error: "Chat service unavailable" });
  }
}
