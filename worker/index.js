const UPSTREAM = "https://raw.githubusercontent.com/nanogenomic/NERFAudit/main/site";
const ROUTES = {
  "/": { file: "/index.html", ct: "text/html; charset=utf-8" },
  "/index.html": { file: "/index.html", ct: "text/html; charset=utf-8" },
  "/install.sh": { file: "/install.sh", ct: "text/plain; charset=utf-8" },
  "/data/observatory.json": { file: "/data/observatory.json", ct: "application/json; charset=utf-8" },
  "/data/live_sandbox.json": { file: "/data/live_sandbox.json", ct: "application/json; charset=utf-8" }
};
const SEC_HEADERS = {
  "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; upgrade-insecure-requests",
  "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), interest-cohort=()"
};

function withHeaders(resp, contentType, cacheCtl) {
  const h = new Headers(resp.headers);
  for (const [k, v] of Object.entries(SEC_HEADERS)) h.set(k, v);
  if (contentType) h.set("Content-Type", contentType);
  if (cacheCtl) h.set("Cache-Control", cacheCtl);
  h.delete("x-github-request-id");
  h.delete("x-fastly-request-id");
  h.delete("via");
  return new Response(resp.body, { status: resp.status, statusText: resp.statusText, headers: h });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.hostname === "www.nerfaudit.com") {
      url.hostname = "nerfaudit.com";
      return Response.redirect(url.toString(), 301);
    }
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method Not Allowed\n", {
        status: 405,
        headers: { ...SEC_HEADERS, "Content-Type": "text/plain; charset=utf-8", "Allow": "GET, HEAD" }
      });
    }
    if (url.pathname === "/robots.txt") {
      return new Response("User-agent: *\nAllow: /\n", {
        status: 200,
        headers: { ...SEC_HEADERS, "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=86400" }
      });
    }
    if (env && env.ASSETS) {
      const assetResp = await env.ASSETS.fetch(request);
      if (assetResp.status !== 404) {
        const route = ROUTES[url.pathname];
        return withHeaders(assetResp, route ? route.ct : null, "public, max-age=300, stale-while-revalidate=600");
      }
    }
    const route = ROUTES[url.pathname];
    if (!route) {
      return new Response("Not Found\n", {
        status: 404,
        headers: { ...SEC_HEADERS, "Content-Type": "text/plain; charset=utf-8" }
      });
    }
    const cache = caches.default;
    const cacheKey = new Request("https://nerfaudit.com" + route.file, { method: "GET" });
    let cached = await cache.match(cacheKey);
    if (!cached) {
      const upstream = await fetch(UPSTREAM + route.file, { cf: { cacheEverything: true, cacheTtl: 300 } });
      if (!upstream.ok) {
        return new Response("Upstream temporarily unavailable\n", {
          status: 502,
          headers: { ...SEC_HEADERS, "Content-Type": "text/plain; charset=utf-8" }
        });
      }
      cached = withHeaders(upstream, route.ct, "public, max-age=300, stale-while-revalidate=600");
      ctx.waitUntil(cache.put(cacheKey, cached.clone()));
    }
    if (request.method === "HEAD") {
      return new Response(null, { status: cached.status, headers: cached.headers });
    }
    return cached;
  }
};
