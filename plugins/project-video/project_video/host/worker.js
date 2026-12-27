// Cloudflare serves static files whole. Safari plays a film only from a server that also sends parts of it.
export default {
  async fetch(request, env) {
    const whole = await env.ASSETS.fetch(request);
    const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("Range") ?? "");
    if (whole.status !== 200 || !range || range[0] === "bytes=-") return whole;
    const film = await whole.arrayBuffer(); // at most 25 MiB, the limit of a static file
    const size = film.byteLength;
    const [first, last] = range[1] ? [Number(range[1]), range[2] ? Number(range[2]) : size - 1] : [Math.max(0, size - Number(range[2])), size - 1];
    const headers = new Headers(whole.headers);
    headers.delete("Content-Length");
    headers.set("Accept-Ranges", "bytes");
    if (first >= size || first > last) {
      headers.set("Content-Range", `bytes */${size}`);
      return new Response(null, { status: 416, headers });
    }
    const end = Math.min(last, size - 1);
    headers.set("Content-Range", `bytes ${first}-${end}/${size}`);
    return new Response(request.method === "HEAD" ? null : film.slice(first, end + 1), { status: 206, headers });
  },
};
