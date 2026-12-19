const QUERIES = {
  "catalog.delta":
    "SELECT id, sku, title, price_cents, cursor_seq FROM catalog WHERE cursor_seq > ? ORDER BY cursor_seq LIMIT 500",
  "catalog.health": "SELECT 1 AS ok",
};

function timingSafeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

export default {
  async fetch(request, env) {
    const expected = "Bearer " + (env.D1_PROXY_TOKEN || "");
    const auth = request.headers.get("authorization") || "";
    if (!env.D1_PROXY_TOKEN || !timingSafeEqual(auth, expected)) {
      return Response.json({ error: "Unauthorized" }, { status: 401 });
    }
    if (request.method !== "POST") {
      return Response.json({ error: "Method Not Allowed" }, { status: 405 });
    }
    const { sqlKey, params = [] } = await request.json();
    const sql = QUERIES[sqlKey];
    if (!sql) {
      return Response.json({ error: "Unknown sqlKey" }, { status: 400 });
    }
    const stmt = env.DB.prepare(sql).bind(...params);
    const result = await stmt.all();
    return Response.json({ results: result.results || [] });
  },
};
