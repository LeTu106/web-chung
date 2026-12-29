// Chuyển tiếp /api/* tới máy chủ dữ liệu trong mạng nội bộ. Trình duyệt không gọi thẳng máy chủ đó.
const TARGET = () => process.env.API_URL ?? "http://127.0.0.1:8000";

async function forward(req: Request) {
  const url = new URL(req.url);
  const headers = new Headers();
  for (const name of ["cookie", "content-type"]) {
    const value = req.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const res = await fetch(TARGET() + url.pathname + url.search, {
      method: req.method,
      headers,
      body: req.method === "GET" ? undefined : await req.text(),
      cache: "no-store",
    });
    const out = new Headers({ "content-type": res.headers.get("content-type") ?? "application/json", "cache-control": "no-store" });
    for (const cookie of res.headers.getSetCookie()) out.append("set-cookie", cookie);
    return new Response(res.body, { status: res.status, headers: out });
  } catch {
    return Response.json({ detail: "Máy chủ dữ liệu chưa sẵn sàng" }, { status: 503 });
  }
}

export { forward as GET, forward as POST, forward as PUT, forward as DELETE };
