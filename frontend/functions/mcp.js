/**
 * MCP reverse proxy: Cloudflare Pages -> Render.
 * The origin secret is added server-side and never reaches browser JavaScript.
 * Manual redirects are forwarded to the browser (needed for Google OAuth).
 */
export async function onRequest({ request, env }) {
    const renderOrigin = (env.RENDER_ORIGIN || "").replace(/\/+$/, "");
    const proxySecret = env.RECALLO_PROXY_SECRET || "";

    if (!renderOrigin || proxySecret.length < 32) {
        return new Response("MCP proxy is not configured.", { status: 500 });
    }

    const incomingUrl = new URL(request.url);
    const upstreamUrl = `${renderOrigin}${incomingUrl.pathname}${incomingUrl.search}`;
    const headers = new Headers(request.headers);

    headers.set("X-Recallo-Proxy-Secret", proxySecret);
    headers.set("X-Forwarded-Host", incomingUrl.host);
    headers.set("X-Forwarded-Proto", incomingUrl.protocol.slice(0, -1));
    headers.delete("host");

    const init = {
        method: request.method,
        headers,
        redirect: "manual",
    };

    if (request.method !== "GET" && request.method !== "HEAD") {
        init.body = request.body;
    }

    return fetch(new Request(upstreamUrl, init));
}
