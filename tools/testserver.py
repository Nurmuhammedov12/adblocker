#!/usr/bin/env python3
"""Lokale Testseite:  python3 tools/testserver.py  ->  http://localhost:8000"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html>
<html lang="de"><meta charset="utf-8"><title>Adblocker-Test</title>
<style>body{font:16px system-ui;max-width:640px;margin:2rem auto}li{margin:.4rem 0}</style>
<h1>Adblocker-Test</h1>
<p>Adblocker an: die ersten vier Zeilen sind blockiert. Die Kontrolle lädt immer.</p>
<ul id="list"></ul>
<script>
const tests = [
  "https://ad.doubleclick.net/test.js",
  "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js",
  "https://www.google-analytics.com/analytics.js",
  "https://www.googletagmanager.com/gtm.js",
  "/kontrolle"
];
for (const url of tests) {
  const item = document.createElement("li");
  item.textContent = "⏳ " + url;
  document.getElementById("list").append(item);
  fetch(url, {mode: "no-cors", cache: "no-store"})
    .then(() => item.textContent = "✅ geladen: " + url)
    .catch(() => item.textContent = "⛔ blockiert (oder offline): " + url);
}
</script></html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (PAGE if self.path == "/" else "ok").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("Testseite: http://localhost:8000  (Beenden mit Strg+C)")
    try:
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
