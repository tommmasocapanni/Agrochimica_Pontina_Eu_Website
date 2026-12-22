#!/usr/bin/env python3
"""Mirror pubblico di www.agrochimicapontina.eu -> copia statica locale.

- Salva una copia RAW (byte originali) in original/.
- Costruisce il sito statico modificabile in site/.
- Non invia form, non usa credenziali, non contatta API interne.
- Richieste sequenziali con piccola pausa (crawling moderato).
"""
from __future__ import annotations

import hashlib
import html as html_mod
import json
import re
import shutil
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = ROOT / "original"
SITE = ROOT / "site"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
BASE = "https://www.agrochimicapontina.eu"
SITE_HOSTS = {"www.agrochimicapontina.eu", "agrochimicapontina.eu"}
ASSET_HOSTS = {
    "cdn.prod.website-files.com",
    "d3e54v103j8qbb.cloudfront.net",
    "ajax.googleapis.com",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
}
SKIP_ASSET_PREFIXES = (
    "https://ajax.googleapis.com/ajax/libs/webfont/",
    "https://www.google.com/recaptcha/",
    "https://fonts.googleapis.com",
    "https://fonts.gstatic.com",
)
# Placeholder Webflow non più disponibile sul CDN (403 anche sul sito pubblico), usato solo in template nascosti
PLACEHOLDER_MAP = {
    "https://cdn.prod.website-files.com/plugins/Basic/assets/placeholder.60f9b1840c.svg": "/assets/media/webflow-placeholder.svg",
}
QUOTE_SAFE = "!'()*-._~"  # compatibile con encodeURIComponent JavaScript
DELAY = 0.15
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9,en;q=0.8"})
_LAST_REQUEST = 0.0


def polite_get(url: str, **kwargs) -> requests.Response:
    global _LAST_REQUEST
    wait = DELAY - (time.time() - _LAST_REQUEST)
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            resp = SESSION.get(url, timeout=45, **kwargs)
            _LAST_REQUEST = time.time()
            if resp.status_code >= 500 and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return resp
        except requests.RequestException:
            _LAST_REQUEST = time.time()
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_short(text: str, n: int = 8) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:n]


def sanitize_name(name: str) -> str:
    name = urllib.parse.unquote(name)
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")
    return name or "file"


def basename_of(url: str) -> str:
    path = urllib.parse.urlsplit(url).path
    return path.rstrip("/").rsplit("/", 1)[-1] or "index"


def local_asset_url(url: str) -> str:
    """Percorso locale deterministico e web-safe per una risorsa remota."""
    u = urllib.parse.urlsplit(url)
    host = u.hostname or ""
    base = sanitize_name(basename_of(url))
    if host == "cdn.prod.website-files.com":
        if "/css/" in u.path:
            return f"/assets/css/{base}"
        if "/js/" in u.path:
            return f"/assets/js/{base}"
        if u.path.startswith("/gsap/"):
            return f"/assets/vendor/gsap/{base}"
        return f"/assets/media/{sha_short(url)}-{base}"
    if host == "d3e54v103j8qbb.cloudfront.net":
        if base.startswith("jquery"):
            return f"/assets/vendor/jquery/{base}"
        return f"/assets/media/{sha_short(url)}-{base}"
    if host == "fonts.gstatic.com":
        return f"/assets/fonts/files/{base}"
    # fallback generico (non previsto per host sconosciuti)
    return f"/assets/vendor/{sanitize_name(host)}/{sha_short(url)}-{base}"


def raw_asset_path(url: str) -> Path:
    u = urllib.parse.urlsplit(url)
    host = u.hostname or "unknown"
    path = u.path.lstrip("/")
    if host == "fonts.gstatic.com":
        return ORIGINAL / "fonts" / "files" / host / path
    return ORIGINAL / "cdn" / host / path


def raw_page_path(url_path: str) -> Path:
    if url_path in ("", "/"):
        return ORIGINAL / "site" / "index.html"
    rel = url_path.strip("/")
    if rel == "404.html":
        return ORIGINAL / "site" / "404.html"
    return ORIGINAL / "site" / f"{rel}.html"


def site_page_path(url_path: str) -> Path:
    if url_path in ("", "/"):
        return SITE / "index.html"
    if url_path == "/404.html":
        return SITE / "404.html"
    return SITE / url_path.strip("/") / "index.html"


def page_url_path(url: str) -> str:
    p = urllib.parse.urlsplit(url).path or "/"
    if p != "/":
        p = p.rstrip("/")
    return p


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


manifest = {"generated_at": None, "base_url": BASE, "pages": {}, "assets": {}, "fonts": {}, "meta_files": {}}
asset_downloaded: dict[str, dict] = {}
page_html: dict[str, bytes] = {}
page_urls: dict[str, str] = {}
queued_assets: set[str] = set()


def record_asset(url: str, data: bytes, local_url: str, raw_path: Path, content_type: str, status: int) -> None:
    write_bytes(raw_path, data)
    manifest["assets"][url] = {
        "url": url,
        "status": status,
        "content_type": content_type,
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "raw_path": str(raw_path.relative_to(ROOT)),
        "local_url": local_url,
    }


def asset_urls_in_css(css: str) -> list[str]:
    urls = []
    for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", css, re.S | re.I):
        u = m.group(2).strip()
        if not u or u.startswith("data:"):
            continue
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("http"):
            urls.append(u)
    return urls


def asset_urls_in_js(js: str) -> list[str]:
    # niente virgola: nei data-attribute Webflow separa più URL video
    pattern = re.compile(r"https://(?:cdn\.prod\.website-files\.com|d3e54v103j8qbb\.cloudfront\.net)/[A-Za-z0-9%._~:/?#@!$&*+;=-]+")
    urls = []
    for m in pattern.finditer(js):
        u = m.group(0).rstrip(".,;\\")
        urls.append(u)
    return urls


def maybe_enqueue_asset(url: str) -> bool:
    url = html_mod.unescape(url).strip()
    if not url or url.startswith("data:"):
        return False
    if url.startswith("//"):
        url = "https:" + url
    # pulizia di eventuali caratteri di delimitazione finiti nell'estrazione
    url = url.rstrip('",;)\' ')
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https"):
        return False
    if any(url.startswith(p) for p in SKIP_ASSET_PREFIXES):
        return False
    if url in PLACEHOLDER_MAP:
        return False
    if u.hostname not in ASSET_HOSTS:
        return False
    if not u.path or u.path == "/":
        return False
    # frammenti non fanno parte della richiesta
    url = urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, u.query, ""))
    if url not in queued_assets:
        queued_assets.add(url)
        return True
    return False


def srcset_urls(value: str) -> list[str]:
    out = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        out.append(part.split()[0])
    return out


def discover_assets_from_html(html: str) -> list[str]:
    found: list[str] = []

    def add(u: str | None):
        if u:
            found.append(u.strip())

    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(True):
        for attr in ("src", "href", "poster", "data-poster-url", "data-video-urls", "data-src", "data-bg"):
            val = tag.get(attr)
            if not val:
                continue
            if attr == "data-video-urls":
                for part in val.split(","):
                    add(part)
            else:
                add(val)
        for attr in ("srcset", "imagesrcset"):
            val = tag.get(attr)
            if val:
                for u in srcset_urls(val):
                    add(u)
        style = tag.get("style")
        if style and "url(" in style:
            for u in asset_urls_in_css(style):
                add(u)
        if tag.name == "meta":
            content = tag.get("content") or ""
            for m in re.finditer(r"https?://[^\s\"']+", content):
                add(m.group(0))
    for style_tag in soup.find_all("style"):
        for u in asset_urls_in_css(style_tag.get_text() or ""):
            add(u)
    # JSON-LD e altri script inline possono contenere URL CDN
    for script_tag in soup.find_all("script"):
        text = script_tag.string or script_tag.get_text() or ""
        stype = (script_tag.get("type") or "").lower()
        if "json" in stype:
            try:
                data = json.loads(text)

                def walk(node):
                    if isinstance(node, dict):
                        for v in node.values():
                            walk(v)
                    elif isinstance(node, list):
                        for v in node:
                            walk(v)
                    elif isinstance(node, str) and node.startswith("http"):
                        add(node)
                walk(data)
                continue
            except Exception:
                pass
        for u in asset_urls_in_js(text):
            add(u)
        for m in re.finditer(r"https?://[^\s\"'<>]+", text):
            add(html_mod.unescape(m.group(0)))
        # template HTML percent-encoded di Webflow (es. script text/x-wf-template)
        if "%3C" in text or "%3c" in text:
            try:
                decoded = urllib.parse.unquote(text)
                if decoded != text:
                    found.extend(discover_assets_from_html(decoded))
            except Exception:
                pass
    return found


def download_asset(url: str, rewrite_js: bool = True) -> None:
    if url in asset_downloaded:
        return
    local_url = local_asset_url(url)
    resp = polite_get(url)
    if resp.status_code != 200:
        print(f"  [WARN] asset {resp.status_code}: {url}")
        return
    raw = resp.content
    content_type = resp.headers.get("content-type", "")
    local_bytes = raw
    raw_path = raw_asset_path(url)
    record_asset(url, raw, local_url, raw_path, content_type, resp.status_code)
    asset_downloaded[url] = manifest["assets"][url]
    is_css = "/css/" in urllib.parse.urlsplit(url).path or "text/css" in content_type or url.lower().split("?")[0].endswith(".css")
    is_js = url.lower().split("?")[0].endswith(".js") or "javascript" in content_type
    if is_css:
        text = raw.decode("utf-8")
        nested = asset_urls_in_css(text)
        for nested_url in nested:
            maybe_enqueue_asset(nested_url)
        # le sostituzioni avvengono dopo il download di tutte le risorse
        text = text.replace("url(\"https://", "url(\"https://")  # no-op, tenuto per chiarezza
        for nested_url in sorted(set(nested), key=len, reverse=True):
            if nested_url in asset_downloaded or nested_url in queued_assets:
                text = text.replace(nested_url, local_asset_url(nested_url))
        local_bytes = text.encode("utf-8")
    elif is_js and rewrite_js:
        text = raw.decode("utf-8", errors="replace")
        for nested_url in asset_urls_in_js(text):
            maybe_enqueue_asset(nested_url)
        for nested_url in sorted(set(asset_urls_in_js(text)), key=len, reverse=True):
            text = text.replace(nested_url, local_asset_url(nested_url))
        local_bytes = text.encode("utf-8")
    write_bytes(SITE / local_url.lstrip("/"), local_bytes)


def download_fonts(families_raw: list[str]) -> None:
    if not families_raw:
        print("  [WARN] nessuna famiglia font rilevata")
        return
    families = []
    seen = set()
    for f in families_raw:
        if f not in seen:
            seen.add(f)
            families.append(f)
    parts = []
    for fam in families:
        if ":" in fam:
            name, weights = fam.split(":", 1)
            name_q = name.strip().replace(" ", "+")
            entries = [w.strip() for w in weights.split(",") if w.strip()]
            has_italic = any("italic" in e for e in entries)
            if has_italic:
                tuples = []
                for e in entries:
                    numeric = e.replace("italic", "")
                    ital = 1 if "italic" in e else 0
                    tuples.append((ital, int(numeric)))
                tuples = sorted(set(tuples), key=lambda t: (t[0], t[1]))
                axis = "ital,wght@" + ";".join(f"{i},{w}" for i, w in tuples)
            else:
                vals = sorted({int(e) for e in entries})
                axis = "wght@" + ";".join(str(v) for v in vals)
            parts.append(f"family={name_q}:{axis}")
        else:
            parts.append(f"family={fam.strip().replace(' ', '+')}")
    css_url = "https://fonts.googleapis.com/css2?" + "&".join(parts) + "&display=swap"
    print(f"Font Google: {css_url}")
    resp = polite_get(css_url, headers={"User-Agent": UA, "Accept": "text/css,*/*;q=0.1"})
    resp.raise_for_status()
    css = resp.text
    write_bytes(ORIGINAL / "fonts" / "google-fonts.css", css.encode("utf-8"))
    manifest["fonts"]["source_url"] = css_url
    manifest["fonts"]["raw_css"] = "original/fonts/google-fonts.css"
    font_urls = sorted(set(re.findall(r"https://fonts\.gstatic\.com/[^)\"']+", css)))
    mapping = {}
    for furl in font_urls:
        fresp = polite_get(furl)
        if fresp.status_code != 200:
            print(f"  [WARN] font {fresp.status_code}: {furl}")
            continue
        raw_p = raw_asset_path(furl)
        write_bytes(raw_p, fresp.content)
        local = local_asset_url(furl)
        write_bytes(SITE / local.lstrip("/"), fresp.content)
        mapping[furl] = local
        manifest["fonts"].setdefault("files", {})[furl] = {
            "status": fresp.status_code,
            "bytes": len(fresp.content),
            "sha256": sha256_bytes(fresp.content),
            "raw_path": str(raw_p.relative_to(ROOT)),
            "local_url": local,
        }
    for furl in sorted(mapping, key=len, reverse=True):
        css = css.replace(furl, mapping[furl])
    css = re.sub(r"/\*[^*]*\*+([^/*][^*]*\*+)*/\s*", lambda m: m.group(0), css)
    write_bytes(SITE / "assets" / "fonts" / "fonts.css", css.encode("utf-8"))
    print(f"  -> {len(font_urls)} file font, {len(css)} byte CSS")


def css_url_site_path(url: str) -> str:
    return local_asset_url(url)


def rewrite_css_asset_urls(text: str) -> str:
    for url in sorted(asset_downloaded.keys(), key=len, reverse=True):
        text = text.replace(url, local_asset_url(url))
    return text


def extract_webfont_families(html: str) -> list[str]:
    fams = []
    for m in re.finditer(r"WebFont\.load\(\{\s*google:\s*\{\s*families:\s*\[([^\]]*)\]", html, re.S):
        for s in re.findall(r"[\"']([^\"']+)[\"']", m.group(1)):
            fams.append(s)
    return fams


def discover_pages() -> None:
    print("== Discovery pagine ==")
    # sitemap + robots
    for path, name in (("/robots.txt", "robots.txt"), ("/sitemap.xml", "sitemap.xml")):
        url = BASE + path
        resp = polite_get(url)
        print(f"{path}: HTTP {resp.status_code}, {len(resp.content)} byte")
        write_bytes(ORIGINAL / "site" / name, resp.content)
        write_bytes(SITE / name, resp.content)
        manifest["meta_files"][url] = {
            "status": resp.status_code,
            "bytes": len(resp.content),
            "sha256": sha256_bytes(resp.content),
            "raw_path": f"original/site/{name}",
            "site_path": name,
        }
    sitemap_xml = (ORIGINAL / "site" / "sitemap.xml").read_text(encoding="utf-8")
    sitemap_urls = re.findall(r"<loc>([^<]+)</loc>", sitemap_xml)
    to_visit = []
    for u in [BASE + "/"] + sitemap_urls:
        p = page_url_path(u)
        if p not in to_visit:
            to_visit.append(p)
    visited: set[str] = set()
    while to_visit:
        p = to_visit.pop(0)
        if p in visited:
            continue
        visited.add(p)
        url = BASE + p if p != "/" else BASE + "/"
        resp = polite_get(url)
        if resp.status_code != 200:
            print(f"  [WARN] pagina {resp.status_code}: {url}")
            continue
        data = resp.content
        raw_p = raw_page_path(p)
        write_bytes(raw_p, data)
        page_html[p] = data
        page_urls[p] = url
        manifest["pages"][url] = {
            "path": p,
            "status": resp.status_code,
            "content_type": resp.headers.get("content-type", ""),
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "raw_path": str(raw_p.relative_to(ROOT)),
            "site_path": str(site_page_path(p).relative_to(ROOT)),
        }
        html = data.decode("utf-8", errors="replace")
        soup = BeautifulSoup(html, "lxml")
        new_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            absu = urllib.parse.urljoin(url, href)
            u = urllib.parse.urlsplit(absu)
            if u.scheme not in ("http", "https"):
                continue
            if (u.hostname or "").lower() not in SITE_HOSTS:
                continue
            # ignora risorse e query string (non presenti nel sito pubblico)
            if re.search(r"\.(?:css|js|png|jpe?g|svg|webp|avif|mp4|webm|pdf|xml|txt|ico)$", u.path, re.I):
                continue
            link_path = page_url_path(absu)
            if link_path not in visited and link_path not in to_visit:
                new_links.append(link_path)
        if new_links:
            print(f"  {p}: {len(new_links)} nuove pagine interne -> {new_links}")
            to_visit.extend(new_links)
        print(f"  OK {p}: {len(data)} byte")
    # pagina 404 personalizzata (risposta reale del sito)
    resp = polite_get(BASE + "/404.html")
    if resp.status_code == 404:
        write_bytes(ORIGINAL / "site" / "404.html", resp.content)
        write_bytes(SITE / "404.html", resp.content)
        manifest["pages"][BASE + "/404.html"] = {
            "path": "/404.html",
            "status": 404,
            "content_type": resp.headers.get("content-type", ""),
            "bytes": len(resp.content),
            "sha256": sha256_bytes(resp.content),
            "raw_path": "original/site/404.html",
            "site_path": "site/404.html",
            "note": "pagina di errore personalizzata (copia di cortesia, non in sitemap)",
        }
        page_html["/404.html"] = resp.content
        page_urls["/404.html"] = BASE + "/404.html"
        print(f"  404 personalizzata: {len(resp.content)} byte")


def collect_page_assets() -> tuple[list[str], list[str]]:
    all_assets: list[str] = []
    families: list[str] = []
    for p, data in page_html.items():
        html = data.decode("utf-8", errors="replace")
        urls = discover_assets_from_html(html)
        for u in urls:
            if maybe_enqueue_asset(u):
                pass
            # tieni elenco per report
            if any(u.startswith(pref) for pref in SKIP_ASSET_PREFIXES) or any(u.startswith("https://") and urllib.parse.urlsplit(u).hostname in ASSET_HOSTS for _ in [0]):
                all_assets.append(u)
        fams = extract_webfont_families(html)
        for f in fams:
            if f not in families:
                families.append(f)
    return sorted(set(all_assets)), families


def download_all_assets() -> None:
    print(f"== Download risorse ({len(queued_assets)} in coda) ==")
    processed: set[str] = set()
    count = 0
    while True:
        pending = sorted(queued_assets - processed)
        if not pending:
            break
        for url in pending:
            processed.add(url)
            before = len(queued_assets)
            download_asset(url)
            count += 1
            if count % 25 == 0:
                print(f"  ... {count} risorse scaricate (coda {len(queued_assets)})")
            if len(queued_assets) > before:
                print(f"  + {len(queued_assets) - before} risorse annidate da {basename_of(url)}")
    print(f"  Totale risorse scaricate: {len(asset_downloaded)}")


# ---------- Riscrittura HTML ----------

def remove_tag_pattern(html: str, pattern: str) -> str:
    return re.sub(pattern, "", html, flags=re.S | re.I)


def rewrite_html_page(path: str, data: bytes, families: list[str]) -> bytes:
    html = data.decode("utf-8")
    original_len = len(html)

    # 1) rimuovi preconnect esterni (CDN, Google Fonts) senza toccare favicon/CSS
    html = remove_tag_pattern(
        html,
        r"<link(?=[^>]*rel=\"preconnect\")(?=[^>]*href=\"https://(?:cdn\.prod\.website-files\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)[^\"]*\")[^>]*>",
    )

    # 2) sostituisci WebFont loader + inline WebFont.load con CSS font locale
    webfont_script = r"<script[^>]+src=\"https://ajax\.googleapis\.com/ajax/libs/webfont/[^\"]*\"[^>]*>\s*</script>"
    html = remove_tag_pattern(html, webfont_script)
    local_fonts_link = '<link href="/assets/fonts/fonts.css" rel="stylesheet" type="text/css"/>'
    replaced_fonts = False
    def repl_webfont_load(m):
        nonlocal replaced_fonts
        replaced_fonts = True
        return local_fonts_link
    html = re.sub(
        r"<script[^>]*>\s*WebFont\.load\(\s*\{.*?\}\s*\);\s*</script>",
        repl_webfont_load,
        html,
        flags=re.S,
    )
    if not replaced_fonts:
        # fallback: inserisci prima del CSS principale
        html = html.replace('<link href="/assets/css/', local_fonts_link + '<link href="/assets/css/', 1)
        if local_fonts_link not in html:
            html = html.replace("</head>", local_fonts_link + "</head>", 1)

    # 3) rimuovi script reCAPTCHA esterno (la funzione backend non è disponibile in statico)
    html = remove_tag_pattern(html, r"<script[^>]+src=\"https://www\.google\.com/recaptcha/api\.js\"[^>]*>\s*</script>")

    # 4) riscrivi URL CDN -> locale (inclusi srcset, style, meta, JSON-LD)
    repl_map: dict[str, str] = {}
    for url, info in asset_downloaded.items():
        repl_map[url] = info["local_url"]
    # varianti con entità HTML
    candidates = []
    for url, loc in repl_map.items():
        candidates.append((url, loc))
        esc = html_mod.escape(url, quote=True)
        if esc != url:
            candidates.append((esc, loc))
        amp = url.replace("&", "&amp;")
        if amp != url:
            candidates.append((amp, loc))
        # variante percent-encoded (template HTML in script text/x-wf-template)
        enc_url = urllib.parse.quote(url, safe=QUOTE_SAFE)
        enc_loc = urllib.parse.quote(loc, safe=QUOTE_SAFE)
        if enc_url != url:
            candidates.append((enc_url, enc_loc))
    for url, loc in PLACEHOLDER_MAP.items():
        candidates.append((url, loc))
        candidates.append((urllib.parse.quote(url, safe=QUOTE_SAFE), urllib.parse.quote(loc, safe=QUOTE_SAFE)))
    # sostituzione per URL più lunghi prima (evita match parziali)
    for url, loc in sorted(set(candidates), key=lambda x: len(x[0]), reverse=True):
        if url in html:
            html = html.replace(url, loc)

    # 4b) i file CSS/JS locali sono stati riscritti (o sono same-origin):
    #     rimuovi gli attributi SRI non più validi e crossorigin
    html = re.sub(r'\s+integrity="sha(?:256|384|512)-[^"]*"', "", html)
    html = re.sub(r'\s+crossorigin="anonymous"', "", html)

    # 4c) metadati SEO: og:image / twitter:image e JSON-LD devono restare URL assoluti
    seo_base = "https://www.agrochimicapontina.eu"
    def absolute_meta(match: re.Match) -> str:
        tag = match.group(0)
        return re.sub(r'content="/assets/', f'content="{seo_base}/assets/', tag)
    html = re.sub(r'<meta\b[^>]*(?:property="og:image"|name="twitter:image")[^>]*>', absolute_meta, html)
    def absolute_jsonld(match: re.Match) -> str:
        body = match.group(2).replace('"/assets/', f'"{seo_base}/assets/')
        return match.group(1) + body + match.group(3)
    html = re.sub(r'(<script[^>]*type="application/ld\+json"[^>]*>)(.*?)(</script>)', absolute_jsonld, html, flags=re.S)

    # 4d) pagina 404: il template Webflow originale contiene link rotti /templates/* e arvora.webflow.io
    if path == "/404.html":
        fixes_404 = {
            'href="https://arvora.webflow.io/blog/the-future-of-solar-energy-trends-innovations"': 'href="/servizi"',
            'href="https://arvora.webflow.io/service/wind-power"': 'href="/servizi"',
            'href="/templates/style-guide"': 'href="/azienda"',
            'href="/templates/changelog"': 'href="/informazioni-legali"',
            'href="https://arvora.webflow.io/404"': 'href="/"',
        }
        for old, new in fixes_404.items():
            html = html.replace(old, new)

    # 5) pagina contatti: sostituisci widget reCAPTCHA (non funzionante senza backend/Google)
    #    con un avviso statico locale, e aggiungi guardia JS + nota sul form.
    if path == "/contatti":
        recaptcha_widget_re = re.compile(
            r'<div data-sitekey="[^"]*" class="w-form-formrecaptcha g-recaptcha[^"]*"></div>'
        )
        notice = (
            '<div class="static-form-notice" role="note" hidden>'
            "Questo modulo non è attivo nella copia statica: l'invio richiede un servizio backend "
            "(es. Formspree, Netlify Forms o un endpoint dedicato). Per contattarci usa email o telefono."
            "</div>"
        )
        html, n = recaptcha_widget_re.subn(notice, html)
        if n == 0:
            print("  [WARN] widget reCAPTCHA non trovato in /contatti")
        # Aggiungi CSS minimale e script di blocco invio (nessuna richiesta di rete)
        extra_style = (
            '<style>.static-form-notice{margin:14px 0;padding:12px 14px;border:1px solid #d9a441;'
            'background:#fff8e6;color:#4a3510;font-size:14px;line-height:1.5;border-radius:4px}'
            '.static-form-notice[hidden]{display:none}</style>'
        )
        form_guard = '<script src="/assets/js/static-form-guard.js" defer></script>'
        html = html.replace("</head>", extra_style + "</head>", 1)
        html = html.replace("</body>", form_guard + "</body>", 1)

    if len(html) == original_len and path != "/contatti":
        print(f"  [WARN] nessuna modifica applicata a {path}")

    out_path = site_page_path(path)
    write_bytes(out_path, html.encode("utf-8"))
    return out_path


def write_support_files() -> None:
    # CSS/JS locali riscritti
    for url, info in asset_downloaded.items():
        local = info["local_url"]
        raw_path = ROOT / info["raw_path"]
        if local.startswith("/assets/css/"):
            text = raw_path.read_text(encoding="utf-8")
            text = rewrite_css_asset_urls(text)
            write_bytes(SITE / local.lstrip("/"), text.encode("utf-8"))
        elif local.startswith("/assets/js/") or local.startswith("/assets/vendor/"):
            if local.endswith(".js"):
                text = raw_path.read_text(encoding="utf-8", errors="replace")
                for nested in sorted(asset_downloaded.keys(), key=len, reverse=True):
                    text = text.replace(nested, asset_downloaded[nested]["local_url"])
                write_bytes(SITE / local.lstrip("/"), text.encode("utf-8"))
    # script guardia form statico
    guard = r"""(function () {
  'use strict';
  // Blocca qualsiasi invio verso backend Webflow/terzi: la copia statica non ha un backend form.
  function blocked(form) {
    var notice = form.querySelector('.static-form-notice');
    if (!notice) {
      notice = document.createElement('div');
      notice.className = 'static-form-notice';
      notice.setAttribute('role', 'note');
      notice.textContent = "Questo modulo non è attivo nella copia statica: l'invio richiede un servizio backend dedicato. Per contattarci usa email o telefono.";
      var submit = form.querySelector('input[type="submit"], button[type="submit"]');
      if (submit && submit.parentNode) submit.parentNode.insertBefore(notice, submit);
      else form.appendChild(notice);
    }
    notice.hidden = false;
    if (notice.scrollIntoView) notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || !form.closest) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    blocked(form);
  }, true);
})();
"""
    write_bytes(SITE / "assets" / "js" / "static-form-guard.js", guard.encode("utf-8"))
    # placeholder trasparente locale per il placeholder Webflow 403 (nascosto nei template CMS)
    placeholder = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" viewBox="0 0 1 1">'
        '<rect width="1" height="1" fill="none"/></svg>\n'
    )
    write_bytes(SITE / "assets" / "media" / "webflow-placeholder.svg", placeholder.encode("utf-8"))


def main() -> None:
    if ORIGINAL.exists():
        shutil.rmtree(ORIGINAL)
    if SITE.exists():
        shutil.rmtree(SITE)
    ORIGINAL.mkdir(parents=True)
    SITE.mkdir(parents=True)

    discover_pages()
    all_assets, families = collect_page_assets()
    print(f"Famiglie font richieste: {families}")
    download_fonts(families)
    download_all_assets()

    print("== Riscrittura HTML e salvataggio site/ ==")
    for p in page_html:
        out = rewrite_html_page(p, page_html[p], families)
        print(f"  {p} -> {out.relative_to(ROOT)}")
    write_support_files()

    manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
    manifest["summary"] = {
        "pages": len(manifest["pages"]),
        "assets": len(manifest["assets"]),
        "font_files": len(manifest["fonts"].get("files", {})),
        "total_original_bytes": sum(v.get("bytes", 0) for v in manifest["pages"].values())
        + sum(v.get("bytes", 0) for v in manifest["assets"].values())
        + sum(v.get("bytes", 0) for v in manifest["fonts"].get("files", {}).values()),
    }
    write_bytes(ORIGINAL / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"))
    write_bytes(ROOT / "tools" / "assets-manifest.json", json.dumps(
        {u: {"local_url": i["local_url"], "raw_path": i["raw_path"], "content_type": i["content_type"], "bytes": i["bytes"]}
         for u, i in manifest["assets"].items()}, indent=2, ensure_ascii=False).encode("utf-8"))
    print("== Completato ==")
    print(json.dumps(manifest["summary"], indent=2))
    print("Pagine:", sorted(manifest["pages"].keys()))


if __name__ == "__main__":
    main()
