#!/usr/bin/env python3
"""Prepara l'artifact statico per GitHub Pages a partire esclusivamente da site/.

- Ricopia site/ in una cartella di output (default: _site/), senza modificare site/.
- Adatta i percorsi assoluti /assets/ e i link interni al base path di GitHub Pages
  (es. /NomeRepository per un project site, "" per un dominio personalizzato).
- Aggiunge la barra finale ai link delle pagine directory, come URL finale di Pages.
- Riscrive URL SEO/JSON-LD/sitemap verso l'origine di deploy (anteprima o dominio).
- In anteprima (host *.github.io) inserisce <meta name="robots" content="noindex, nofollow">
  in ogni pagina; robots.txt resta scansionabile (nessun Disallow) e punta alla sitemap
  dell'anteprima, così i crawler possono leggere il meta noindex.
- In produzione (dominio personalizzato, host diverso da *.github.io) lascia indicizzabile
  il sito e genera robots.txt/sitemap verso il dominio.

Uso tipico (workflow GitHub Actions):
    python3 tools/build_pages.py --source site --output _site \
        --base-path "/NomeRepository" \
        --base-url "https://utente.github.io/NomeRepository"

Solo libreria standard Python 3.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "site"
DEFAULT_OUTPUT = ROOT / "_site"
ORIGINAL_ORIGIN = "https://www.agrochimicapontina.eu"
PREVIEW_META = '<meta name="robots" content="noindex, nofollow"/>'
HREF_RE = re.compile(r"\b(href)=([\"'])([^\"']*)\2", re.I)
ROBOTS_META_RE = re.compile(r'<meta\b[^>]*\bname=["\']robots["\'][^>]*>', re.I)
ROBOTS_META_CONTENT_RE = re.compile(r'\bcontent=["\']([^"\']*)["\']', re.I)
ROBOTS_DISALLOW_RE = re.compile(r"(?im)^\s*Disallow\s*:")


def normalize_base_path(raw: str) -> str:
    value = (raw or "").strip()
    if value in ("", "/"):
        return ""
    if not value.startswith("/"):
        raise SystemExit(f"ERRORE: --base-path deve iniziare con '/': {raw!r}")
    if ".." in value.split("/"):
        raise SystemExit(f"ERRORE: --base-path non valido: {raw!r}")
    return value.rstrip("/")


def normalize_base_url(raw: str) -> str:
    value = (raw or "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise SystemExit(f"ERRORE: --base-url deve essere un URL http(s) assoluto: {raw!r}")
    if parsed.query or parsed.fragment:
        raise SystemExit(f"ERRORE: --base-url non può contenere query o fragment: {raw!r}")
    return value


def is_preview_base_url(base_url: str) -> bool:
    host = (urllib.parse.urlsplit(base_url).hostname or "").lower()
    return host == "github.io" or host.endswith(".github.io")


def rewrite_page_href(value: str, base_path: str, source: Path) -> str:
    """Riscrive un href root-relative; aggiunge '/' finale alle pagine directory."""
    if not value.startswith("/") or value.startswith("//"):
        return value
    parsed = urllib.parse.urlsplit(value)
    path = parsed.path
    if not path.startswith("/"):
        return value
    if base_path and (path == base_path or path.startswith(base_path + "/")):
        # Già prefissato (es. secondo passaggio su stringhe JSON-LD): evita doppi prefissi.
        return value
    rel = path.strip("/")
    if rel == "":
        new_path = f"{base_path}/"
    elif (source / rel / "index.html").is_file():
        new_path = f"{base_path}/{rel}/"
    else:
        new_path = f"{base_path}{path}"
    return urllib.parse.urlunsplit(("", "", new_path, parsed.query, parsed.fragment))


def rewrite_root_assets(text: str, base_path: str) -> str:
    """Prefissa i soli riferimenti root-relative /assets/ (non URL assoluti)."""
    if not base_path:
        return text
    return re.sub(
        r"(?<![A-Za-z0-9._~:/?#-])/assets/",
        lambda _m: f"{base_path}/assets/",
        text,
    )


def rewrite_jsonld(text: str, base_path: str, source: Path) -> str:
    """Riscrive stringhe root-relative e verso il dominio originale nei blocchi JSON-LD."""

    def transform(value):
        if isinstance(value, dict):
            return {k: transform(v) for k, v in value.items()}
        if isinstance(value, list):
            return [transform(v) for v in value]
        if isinstance(value, str):
            if value.startswith("/") and not value.startswith("//"):
                return rewrite_page_href(value, base_path, source)
        return value

    def repl(match: re.Match) -> str:
        opening, body, closing = match.group(1), match.group(2), match.group(3)
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return match.group(0)
        rendered = json.dumps(transform(data), ensure_ascii=False, indent=2)
        return f"{opening}{rendered}{closing}"

    return re.sub(
        r'(<script[^>]*type="application/ld\+json"[^>]*>)(.*?)(</script>)',
        repl,
        text,
        flags=re.S | re.I,
    )


def transform_html(text: str, base_path: str, base_url: str, source: Path, preview: bool) -> str:
    # 1) URL assoluti SEO/JSON-LD: dal dominio originale all'origine di deploy corrente.
    text = text.replace(ORIGINAL_ORIGIN, base_url)

    # 2) Link interni root-relative (href): base path + '/' finale per le pagine.
    text = HREF_RE.sub(
        lambda m: f"{m.group(1)}={m.group(2)}{rewrite_page_href(m.group(3), base_path, source)}{m.group(2)}",
        text,
    )
    if base_path:
        # 3) Asset root-relative /assets/ in attributi, stili inline, JSON w-json, JS inline.
        text = rewrite_root_assets(text, base_path)
        # 4) Template Webflow percent-encoded (encodeURIComponent di "/assets/").
        encoded_base = urllib.parse.quote(base_path, safe="")
        text = text.replace("%2Fassets%2F", f"{encoded_base}%2Fassets%2F")

    # 5) URL root-relative dentro JSON-LD (es. "url": "/aua").
    text = rewrite_jsonld(text, base_path, source)

    # 6) Anteprima: noindex su tutte le pagine, senza toccare il design.
    if preview:
        text = ROBOTS_META_RE.sub("", text)
        text, count = re.subn(
            r"(<head(?:\s[^>]*)?>)",
            lambda m: f"{m.group(1)}{PREVIEW_META}",
            text,
            count=1,
            flags=re.I,
        )
        if count != 1:
            raise SystemExit("ERRORE: tag <head> non trovato in una pagina HTML")
    return text


def rewrite_sitemap(text: str, base_url: str, source: Path) -> str:
    def repl(match: re.Match) -> str:
        url = match.group(1)
        parsed = urllib.parse.urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin != ORIGINAL_ORIGIN:
            return match.group(0)
        path = parsed.path or "/"
        rel = path.strip("/")
        if rel == "":
            new_url = f"{base_url}/"
        elif (source / rel / "index.html").is_file():
            new_url = f"{base_url}/{rel}/"
        else:
            new_url = f"{base_url}{path}"
        if parsed.query:
            new_url += f"?{parsed.query}"
        if parsed.fragment:
            new_url += f"#{parsed.fragment}"
        return f"<loc>{new_url}</loc>"

    return re.sub(r"<loc>([^<]+)</loc>", repl, text)


def has_unprefixed_assets(text: str) -> bool:
    """True se resta un riferimento root-relative /assets/ non prefissato."""
    return bool(re.search(r"(?<![A-Za-z0-9._~:/?#&;=%+-])/assets/", text))


def has_unprefixed_encoded_assets(text: str, base_path: str) -> bool:
    """True se resta un template %2Fassets%2F senza base path percent-encoded."""
    if not base_path or "%2Fassets%2F" not in text:
        return False
    encoded_base = urllib.parse.quote(base_path, safe="")
    return "%2Fassets%2F" in text.replace(f"{encoded_base}%2Fassets%2F", "")


def validate_output(output: Path, source_html_count: int, base_path: str, base_url: str, preview: bool) -> None:
    """Controlli minimi di sicurezza sull'artefatto prima dell'upload."""
    errors: list[str] = []
    html_files = sorted(output.rglob("*.html"))
    if len(html_files) != source_html_count:
        errors.append(f"pagine HTML: attese {source_html_count}, trovate {len(html_files)}")
    for path in html_files:
        rel = path.relative_to(output)
        text = path.read_text(encoding="utf-8")
        metas = [m.group(0) for m in ROBOTS_META_RE.finditer(text)]
        if preview:
            if len(metas) != 1 or "noindex" not in metas[0].lower() or "nofollow" not in metas[0].lower():
                errors.append(f"{rel}: meta robots noindex,nofollow mancante o duplicato")
        else:
            for meta in metas:
                content_match = ROBOTS_META_CONTENT_RE.search(meta)
                content = content_match.group(1).lower() if content_match else ""
                if "noindex" in content or "nofollow" in content:
                    errors.append(f"{rel}: meta robots {content!r} inatteso in produzione")
        if base_path:
            if has_unprefixed_assets(text):
                errors.append(f"{rel}: riferimento /assets/ non prefissato")
            if has_unprefixed_encoded_assets(text, base_path):
                errors.append(f"{rel}: template %2Fassets%2F non prefissato")
            for match in HREF_RE.finditer(text):
                href = match.group(3)
                if not href.startswith("/") or href.startswith("//"):
                    continue
                if href != base_path and not href.startswith(base_path + "/"):
                    errors.append(f"{rel}: href non prefissato {href!r}")
    for path in sorted(output.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".css", ".js"):
            continue
        text = path.read_text(encoding="utf-8")
        if base_path and has_unprefixed_assets(text):
            errors.append(f"{path.relative_to(output)}: riferimento /assets/ non prefissato")
    robots_path = output / "robots.txt"
    robots = robots_path.read_text(encoding="utf-8") if robots_path.is_file() else ""
    if not robots_path.is_file():
        errors.append("robots.txt mancante")
    elif preview:
        if ROBOTS_DISALLOW_RE.search(robots):
            errors.append("robots.txt: Disallow presente in anteprima (scansione da consentire)")
    elif re.search(r"(?im)^\s*Disallow:\s*/\s*$", robots):
        errors.append("robots.txt: Disallow: / blocca la produzione")
    if f"Sitemap: {base_url}/sitemap.xml" not in robots:
        errors.append(f"robots.txt: Sitemap verso {base_url}/sitemap.xml mancante")
    sitemap = output / "sitemap.xml"
    if sitemap.is_file():
        for loc in re.findall(r"<loc>([^<]+)</loc>", sitemap.read_text(encoding="utf-8")):
            if not loc.startswith(f"{base_url}/"):
                errors.append(f"sitemap.xml: URL fuori base {loc!r}")
    if errors:
        preview_errors = "\n  ".join(errors[:20])
        raise SystemExit(f"ERRORE: validazione artefatto fallita ({len(errors)} problemi):\n  {preview_errors}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepara l'artifact GitHub Pages dal sito statico locale")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE), help="Cartella sorgente (default: site/)")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Cartella output (default: _site/)")
    parser.add_argument("--base-path", default="", help="Base path di Pages (es. /NomeRepository o vuoto)")
    parser.add_argument("--base-url", default=ORIGINAL_ORIGIN, help="URL base completo del deploy")
    parser.add_argument(
        "--mode",
        choices=("auto", "preview", "production"),
        default="auto",
        help="auto: preview se base-url è *.github.io, altrimenti production",
    )
    args = parser.parse_args()

    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    base_path = normalize_base_path(args.base_path)
    base_url = normalize_base_url(args.base_url)
    url_base_path = urllib.parse.urlsplit(base_url).path.rstrip("/")
    if url_base_path != base_path:
        raise SystemExit(
            f"ERRORE: --base-path {base_path or '/'!r} non corrisponde al percorso di "
            f"--base-url ({url_base_path or '/'!r})"
        )

    if not (source / "index.html").is_file():
        raise SystemExit(f"ERRORE: sorgente non valida (manca index.html): {source}")
    if (
        output == source
        or source in output.parents
        or output in source.parents
        or output == ROOT
        or output == Path(output.anchor)
        or output == Path.home()
        or output == Path.cwd()
    ):
        raise SystemExit(
            "ERRORE: --output non può coincidere con site/, la root, la home, la cwd "
            "o essere annidato in site/"
        )

    if args.mode == "auto":
        preview = is_preview_base_url(base_url)
        mode = "preview" if preview else "production"
    else:
        preview = args.mode == "preview"
        mode = args.mode

    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(source, output)

    counts = {"html": 0, "css": 0, "js": 0}
    for path in sorted(output.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix == ".html":
            text = path.read_text(encoding="utf-8")
            path.write_text(
                transform_html(text, base_path, base_url, source, preview),
                encoding="utf-8",
            )
            counts["html"] += 1
        elif suffix == ".css":
            text = path.read_text(encoding="utf-8")
            path.write_text(rewrite_root_assets(text, base_path), encoding="utf-8")
            counts["css"] += 1
        elif suffix == ".js":
            text = path.read_text(encoding="utf-8")
            path.write_text(rewrite_root_assets(text, base_path), encoding="utf-8")
            counts["js"] += 1

    sitemap = output / "sitemap.xml"
    if sitemap.is_file():
        sitemap.write_text(
            rewrite_sitemap(sitemap.read_text(encoding="utf-8"), base_url, source),
            encoding="utf-8",
        )

    robots = output / "robots.txt"
    text = robots.read_text(encoding="utf-8") if robots.is_file() else ""
    text = text.replace(ORIGINAL_ORIGIN, base_url)
    if "Sitemap:" not in text:
        text = f"Sitemap: {base_url}/sitemap.xml\n{text}"
    if not text.endswith("\n"):
        text += "\n"
    robots.write_text(text, encoding="utf-8")

    # GitHub Pages non deve eseguire Jekyll sull'artifact.
    (output / ".nojekyll").write_bytes(b"")

    validate_output(output, counts["html"], base_path, base_url, preview)

    print(
        f"Modalità: {mode} "
        f"({'noindex via meta, robots.txt scansionabile' if preview else 'indicizzabile'})"
    )
    print(f"Base path: {base_path or '/'}")
    print(f"Base URL: {base_url}/")
    print(f"Output: {output} (html={counts['html']}, css={counts['css']}, js={counts['js']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
