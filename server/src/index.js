// Cloudflare Worker: zählt anonym, wie viele Study-App-Instanzen gerade offen sind.
//
//   POST /ping   {"id": "<32 hex>", "version": "1.2"}  -> Lebenszeichen (alle 5 Minuten)
//   POST /bye    {"id": "<32 hex>"}                     -> App wurde geschlossen
//   GET  /stats  Header "Authorization: Bearer <ADMIN_TOKEN>" -> Zahlen, nur für den Ersteller
//
// Gespeichert wird pro Installation nur eine zufällige ID, Zeitstempel und die App-Version.
// Keine Namen, keine Noten, keine IP-Adressen.

const ONLINE_WINDOW = 6 * 60; // Sekunden: wer in den letzten 6 Minuten gepingt hat, gilt als "offen"
const ID_RE = /^[a-f0-9]{32}$/;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

async function readId(request) {
  const body = await request.json().catch(() => null);
  if (!body || typeof body.id !== "string" || !ID_RE.test(body.id)) return null;
  const version = typeof body.version === "string" ? body.version.slice(0, 20) : "";
  return { id: body.id, version };
}

// Vergleich in konstanter Zeit, damit der Schlüssel nicht über Antwortzeiten erraten werden kann
function safeEqual(a, b) {
  const enc = new TextEncoder();
  const x = enc.encode(a);
  const y = enc.encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const now = Math.floor(Date.now() / 1000);

    if (request.method === "POST" && url.pathname === "/ping") {
      const p = await readId(request);
      if (!p) return json({ error: "bad request" }, 400);
      await env.DB.prepare(
        `INSERT INTO sessions (id, first_seen, last_seen, closed, version) VALUES (?1, ?2, ?2, 0, ?3)
         ON CONFLICT(id) DO UPDATE SET last_seen = ?2, closed = 0, version = ?3`
      ).bind(p.id, now, p.version).run();
      return new Response(null, { status: 204 });
    }

    if (request.method === "POST" && url.pathname === "/bye") {
      const p = await readId(request);
      if (!p) return json({ error: "bad request" }, 400);
      await env.DB.prepare("UPDATE sessions SET closed = 1 WHERE id = ?1").bind(p.id).run();
      return new Response(null, { status: 204 });
    }

    if (request.method === "GET" && url.pathname === "/stats") {
      const auth = request.headers.get("authorization") || "";
      const token = auth.startsWith("Bearer ") ? auth.slice(7) : "";
      if (!env.ADMIN_TOKEN || !token || !safeEqual(token, env.ADMIN_TOKEN)) {
        return json({ error: "unauthorized" }, 401);
      }
      const one = (sql, ...args) => env.DB.prepare(sql).bind(...args).first("n");
      const [online, heute, woche, total] = await Promise.all([
        one("SELECT COUNT(*) AS n FROM sessions WHERE closed = 0 AND last_seen > ?1", now - ONLINE_WINDOW),
        one("SELECT COUNT(*) AS n FROM sessions WHERE last_seen > ?1", now - 86400),
        one("SELECT COUNT(*) AS n FROM sessions WHERE last_seen > ?1", now - 7 * 86400),
        one("SELECT COUNT(*) AS n FROM sessions"),
      ]);
      // Aufräumen: Installationen, die seit 180 Tagen nichts gesendet haben
      await env.DB.prepare("DELETE FROM sessions WHERE last_seen < ?1").bind(now - 180 * 86400).run();
      return json({ online, heute, woche, total, zeit: now });
    }

    return json({ error: "not found" }, 404);
  },
};
