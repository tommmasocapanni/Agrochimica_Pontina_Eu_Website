#!/usr/bin/env python3
"""Server statico locale per il sito Agrochimica Pontina (solo stdlib).

Uso:
    python3 tools/serve.py [--port 8080] [--host 127.0.0.1]

- Serve la cartella site/ (oppure un artefatto creato da build_pages.py con --site _site)
- Supporta URL puliti senza redirect: /azienda -> site/azienda/index.html
- Restituisce site/404.html con status 404 per percorsi inesistenti
- Con --base-path /NomeRepo monta il sito sotto quel prefisso (es. project site GitHub Pages)
- Con --pages emula GitHub Pages: redirect 301 da /azienda ad /azienda/ e 404 fuori dal base path
"""
from __future__ import annotations

import argparse
import mimetypes
import posixpath
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

EXTRA_TYPES = {
    ".avif": "image/avif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".json": "application/json; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}


class StaticHandler(BaseHTTPRequestHandler):
    server_version = "AgrochimicaStatic/1.0"
    site_root = SITE
    base_path = ""
    pages_mode = False

    def log_message(self, fmt: str, *args) -> None:
        if getattr(self.server, "verbose", False):
            super().log_message(fmt, *args)

    def do_HEAD(self) -> None:
        self._serve(send_body=False)

    def do_GET(self) -> None:
        self._serve(send_body=True)

    def _pages_redirect(self) -> str | None:
        """Simula il redirect 301 di GitHub Pages verso la directory con slash finale."""
        if not self.pages_mode:
            return None
        split = urllib.parse.urlsplit(self.path)
        raw_path = split.path
        decoded = urllib.parse.unquote(raw_path)
        prefix = self.base_path
        if prefix:
            if decoded == prefix:
                location = prefix + "/"
                return location + (f"?{split.query}" if split.query else "")
            if not decoded.startswith(prefix + "/"):
                return None
        rel = decoded[len(prefix):] if prefix else decoded
        if not rel or rel.endswith("/"):
            return None
        norm = posixpath.normpath("/" + rel.lstrip("/"))
        root = self.site_root.resolve()
        candidate = (root / norm.lstrip("/")).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        if candidate.is_dir():
            location = raw_path + "/"
            return location + (f"?{split.query}" if split.query else "")
        return None

    def _resolve(self, url_path: str) -> tuple[Path | None, int]:
        split = urllib.parse.urlsplit(url_path)
        decoded = urllib.parse.unquote(split.path)
        prefix = self.base_path
        if prefix:
            if decoded == prefix:
                decoded = "/"
            elif decoded.startswith(prefix + "/"):
                decoded = decoded[len(prefix):]
            else:
                return None, 404
        # normalizza e impedisce path traversal
        norm = posixpath.normpath("/" + decoded.lstrip("/"))
        if decoded.endswith("/") and norm != "/":
            norm += "/"
        rel = norm.lstrip("/")
        root = self.site_root.resolve()
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            return None, 403
        if target.is_dir():
            index = target / "index.html"
            if index.is_file():
                return index, 200
            return None, 404
        if target.is_file():
            return target, 200
        if not self.pages_mode:
            # URL pulito: /azienda -> site/azienda/index.html (senza redirect)
            candidate = (root / rel) / "index.html"
            try:
                candidate.relative_to(root)
            except ValueError:
                return None, 403
            if candidate.is_file():
                return candidate, 200
        # variante .html (es. /404.html)
        if not rel.endswith(".html"):
            alt = root / (rel + ".html")
            try:
                alt.relative_to(root)
            except ValueError:
                return None, 403
            if alt.is_file():
                return alt, 200
        return None, 404

    def _serve(self, send_body: bool) -> None:
        if self.pages_mode:
            location = self._pages_redirect()
            if location is not None:
                self.send_response(301)
                self.send_header("Location", location)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        target, status = self._resolve(self.path)
        if target is None:
            not_found = self.site_root / "404.html"
            if status == 404 and not_found.is_file():
                data = not_found.read_bytes()
                self._send(404, "text/html; charset=utf-8", data, send_body)
                return
            msg = (f"{status} Not Found\n").encode()
            self._send(status, "text/plain; charset=utf-8", msg, send_body)
            return
        data = target.read_bytes()
        ctype = EXTRA_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self._send(status, ctype, data, send_body, target)

    def _send(self, status: int, ctype: str, data: bytes, send_body: bool, target: Path | None = None) -> None:
        start, end = 0, len(data) - 1
        partial = False
        range_header = self.headers.get("Range") if target and ctype.startswith("video/") else None
        if range_header and range_header.startswith("bytes="):
            try:
                r = range_header.split("=", 1)[1].split(",")[0].strip()
                a, b = (r.split("-", 1) + [""])[:2]
                if a:
                    start = int(a)
                    end = int(b) if b else len(data) - 1
                elif b:
                    start = max(0, len(data) - int(b))
                if start > end or start >= len(data) or start < 0:
                    raise ValueError
                partial = True
            except Exception:
                start, end = 0, len(data) - 1
                partial = False
        body = data[start : end + 1]
        self.send_response(206 if partial else status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if send_body:
            self.wfile.write(body)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Server statico locale Agrochimica Pontina")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--site", default=str(SITE))
    parser.add_argument("--base-path", default="", help="Prefisso URL (es. /NomeRepository); default: root")
    parser.add_argument("--pages", action="store_true", help="Emula redirect 301 e 404 di GitHub Pages")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    site_path = Path(args.site).resolve()
    if not (site_path / "index.html").is_file():
        print(f"ERRORE: {site_path}/index.html non trovato. Esegui prima tools/mirror_site.py", file=sys.stderr)
        sys.exit(1)
    base_path = args.base_path.strip().rstrip("/")
    if base_path and (not base_path.startswith("/") or ".." in base_path.split("/")):
        print("ERRORE: --base-path deve iniziare con '/' e non contenere '..'", file=sys.stderr)
        sys.exit(1)

    class Handler(StaticHandler):
        site_root = site_path

    Handler.base_path = base_path
    Handler.pages_mode = args.pages
    httpd = Server((args.host, args.port), Handler)
    httpd.verbose = args.verbose
    print(f"Serving {site_path} su http://{args.host}:{args.port}{base_path}/ (Ctrl+C per fermare)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer fermato.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
