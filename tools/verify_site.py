#!/usr/bin/env python3
"""Verifica statica della copia locale: link/risorse, residui CDN, integrità metadati."""
from __future__ import annotations

import hashlib
import html as html_mod
import json
import re
import sys
import urllib.parse
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ORIGINAL = ROOT / "original"
CDN_MARKERS = (
    "cdn.prod.website-files.com",
    "d3e54v103j8qbb.cloudfront.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "ajax.googleapis.com/ajax/libs/webfont",
    "www.google.com/recaptcha",
    "www.gstatic.com/recaptcha",
)
EXTRA_TYPES = {".html", ".css", ".js", ".json", ".xml", ".txt", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".mp4", ".webm", ".woff2", ".woff", ".ico"}


def resolve_local(url: str) -> Path | None:
    if not url:
        return None
    if url.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if url.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        return None
    path = urllib.parse.urlsplit(url).path
    if not path.startswith("/"):
        return None
    decoded = urllib.parse.unquote(path)
    rel = decoded.lstrip("/")
    if rel == "":
        return SITE / "index.html"
    cands = [SITE / rel]
    if not rel.endswith("/"):
        cands += [SITE / rel / "index.html", SITE / (rel + ".html")]
    else:
        cands.append(SITE / rel / "index.html")
    for c in cands:
        if c.is_file():
            return c
    return None


def extract_refs_from_html(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "lxml")
    refs = {"assets": set(), "links": set(), "external_links": set(), "fragments": set()}
    for tag in soup.find_all(True):
        for attr in ("src", "href", "poster", "data-poster-url", "data-video-urls", "data-src", "data-bg"):
            val = tag.get(attr)
            if not val:
                continue
            vals = val.split(",") if attr == "data-video-urls" else [val]
            for v in vals:
                v = v.strip()
                if not v:
                    continue
                if tag.name == "a" and attr == "href":
                    if v == "#":
                        refs["fragments"].add("#")
                    elif v.startswith(("#", "mailto:", "tel:", "javascript:")):
                        continue
                    elif v.startswith("http"):
                        refs["external_links"].add(v)
                    else:
                        refs["links"].add(v)
                else:
                    refs["assets"].add(v)
        for attr in ("srcset", "imagesrcset"):
            val = tag.get(attr)
            if val:
                for part in val.split(","):
                    if part.strip():
                        refs["assets"].add(part.strip().split()[0])
        style = tag.get("style") or ""
        if "url(" in style:
            for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", html_mod.unescape(style)):
                if not m.group(2).startswith("data:"):
                    refs["assets"].add(m.group(2))
        if tag.name == "meta":
            content = tag.get("content") or ""
            if content.startswith("http") or content.startswith("/assets/"):
                if any(k in (tag.get("property", "") + tag.get("name", "")) for k in ("og:image", "twitter:image")):
                    refs["assets"].add(content)
        if tag.name == "script":
            text = tag.string or tag.get_text() or ""
            stype = (tag.get("type") or "").lower()
            if "json" in stype:
                try:
                    data = json.loads(text)
                    def walk(n):
                        if isinstance(n, dict):
                            for x in n.values(): walk(x)
                        elif isinstance(n, list):
                            for x in n: walk(x)
                        elif isinstance(n, str) and n.startswith("/assets/"):
                            refs["assets"].add(n)
                    walk(data)
                except Exception:
                    pass
    return refs


def check_css_js_refs() -> dict:
    missing = []
    cdn_hits = []
    for p in list((SITE / "assets").rglob("*.css")) + list((SITE / "assets").rglob("*.js")):
        text = p.read_text(encoding="utf-8", errors="replace")
        if p.suffix == ".css":
            for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", text):
                u = m.group(2)
                if u.startswith("data:"):
                    continue
                if u.startswith("http") or u.startswith("//"):
                    if any(c in u for c in CDN_MARKERS):
                        cdn_hits.append((str(p.relative_to(ROOT)), u))
                elif u.startswith("/"):
                    if resolve_local(u) is None:
                        missing.append((str(p.relative_to(ROOT)), u))
    return {"missing_css_asset_refs": missing, "cdn_hits_css_js": cdn_hits}


def compare_page(raw_path: Path, site_path: Path) -> dict:
    raw_html = raw_path.read_text(encoding="utf-8", errors="replace")
    site_html = site_path.read_text(encoding="utf-8", errors="replace")
    a = BeautifulSoup(raw_html, "lxml")
    b = BeautifulSoup(site_html, "lxml")

    def text_norm(s):
        return re.sub(r"\s+", " ", s).strip()

    def meta(soup, attr, name):
        tag = soup.find("meta", attrs={attr: name})
        return tag.get("content") if tag else None

    issues = []
    # confronti contenuto essenziale
    if a.title.string != b.title.string:
        issues.append("title cambiato")
    if meta(a, "name", "description") != meta(b, "name", "description"):
        issues.append("meta description cambiata")
    if a.get("lang") != b.get("lang"):
        issues.append("lang cambiato")
    alts_a = [t.get("alt") for t in a.find_all(attrs={"alt": True})]
    alts_b = [t.get("alt") for t in b.find_all(attrs={"alt": True})]
    if alts_a != alts_b:
        issues.append(f"alt text diversi: {len(alts_a)} vs {len(alts_b)}")
    heads_a = [text_norm(t.get_text()) for t in a.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
    heads_b = [text_norm(t.get_text()) for t in b.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
    if heads_a != heads_b:
        issues.append(f"heading diversi: {len(heads_a)} vs {len(heads_b)}")
    # link interni (esclusi disclaimer/legali generati)
    links_a = []
    links_b = []
    for soup, out in ((a, links_a), (b, links_b)):
        for tag in soup.find_all("a", href=True):
            h = tag["href"]
            if h.startswith("/") and not h.startswith("//"):
                out.append(h)
    if links_a != links_b:
        issues.append(f"link interni diversi: {len(links_a)} vs {len(links_b)}")
    # canonical presenza
    can_a = a.find("link", rel=lambda x: x and "canonical" in x)
    can_b = b.find("link", rel=lambda x: x and "canonical" in x)
    if bool(can_a) != bool(can_b):
        issues.append("canonical presenza cambiata")
    # tag counts (indicativo)
    tags_a = {t.name: len(a.find_all(t.name)) for t in a.find_all()}
    tags_b = {t.name: len(b.find_all(t.name)) for t in b.find_all()}
    for k in ("h1", "h2", "h3", "h4", "h5", "h6", "img", "video", "source", "form", "input", "select", "textarea", "a", "section", "article"):
        if tags_a.get(k, 0) != tags_b.get(k, 0):
            issues.append(f"conteggio <{k}>: {tags_a.get(k, 0)} -> {tags_b.get(k, 0)}")
    return {
        "issues": issues,
        "title": b.title.string if b.title else None,
        "h1": [text_norm(t.get_text()) for t in b.find_all("h1")],
        "canonical_present": bool(can_b),
        "jsonld_blocks": len(b.find_all("script", attrs={"type": "application/ld+json"})),
        "links_internal": len(links_b),
        "hreflang_count": len(b.find_all("link", attrs={"hreflang": True})),
    }


def main() -> int:
    report = {"pages": {}, "missing_local_refs": [], "cdn_residuals_in_html": [], "external_asset_refs": [], "absolute_original_domain_assets": [], "summary": {}}
    html_files = sorted(p for p in SITE.rglob("*.html"))
    all_missing = []
    all_cdn = []
    OWN_PREFIX = "https://www.agrochimicapontina.eu/assets/"
    for p in html_files:
        rel = str(p.relative_to(SITE))
        refs = extract_refs_from_html(p)
        missing = []
        for u in sorted(refs["assets"] | refs["links"]):
            if u.startswith(OWN_PREFIX):
                local = u[len("https://www.agrochimicapontina.eu"):]
                ok = resolve_local(local) is not None
                report["absolute_original_domain_assets"].append({"page": rel, "url": u, "local_ok": ok})
                if not ok:
                    missing.append(u)
                continue
            if u.startswith("http"):
                if any(c in u for c in CDN_MARKERS):
                    all_cdn.append((rel, u))
                else:
                    report["external_asset_refs"].append({"page": rel, "url": u})
                continue
            if u.startswith("/") and resolve_local(u) is None:
                missing.append(u)
        if missing:
            all_missing.append({"page": rel, "urls": missing})
        # ricerca marker CDN residui nel sorgente HTML (esclusi link esterni e JS runtime)
        raw = p.read_text(encoding="utf-8", errors="replace")
        for marker in CDN_MARKERS:
            if marker in raw:
                all_cdn.append((rel, marker))
        report["pages"][rel] = {
            "assets": len(refs["assets"]),
            "links_internal": len(refs["links"]),
            "external_links": len(refs["external_links"]),
            "href_hash_count": len(refs["fragments"]),
            "missing": missing,
        }
    report["missing_local_refs"] = all_missing
    report["cdn_residuals_in_html"] = [{"page": p, "marker": m} for p, m in all_cdn]
    report["css_js"] = check_css_js_refs()
    # confronto pagine raw -> site
    manifest = json.loads((ORIGINAL / "manifest.json").read_text(encoding="utf-8"))
    comparisons = {}
    for url, info in manifest["pages"].items():
        raw_path = ROOT / info["raw_path"]
        site_path = ROOT / info["site_path"]
        if raw_path.is_file() and site_path.is_file():
            comparisons[url] = compare_page(raw_path, site_path)
    report["page_comparisons"] = comparisons
    # integrità raw
    raw_mismatch = []
    for url, info in manifest["assets"].items():
        rp = ROOT / info["raw_path"]
        if not rp.is_file():
            raw_mismatch.append({"url": url, "reason": "raw mancante"})
        elif hashlib.sha256(rp.read_bytes()).hexdigest() != info["sha256"]:
            raw_mismatch.append({"url": url, "reason": "sha256 raw non corrisponde"})
    report["raw_integrity_mismatches"] = raw_mismatch
    # file non referenziati? controllo asset/media/fonts non usati
    all_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in list(SITE.rglob("*.html")) + list(SITE.rglob("*.css")) + list(SITE.rglob("*.js")))
    unused_media = []
    for p in (SITE / "assets" / "media").glob("*"):
        if p.name not in all_text:
            unused_media.append(p.name)
    report["unused_media_files"] = unused_media

    report["summary"] = {
        "html_pages": len(html_files),
        "total_local_missing_refs": sum(len(x["urls"]) for x in all_missing),
        "cdn_residuals_in_html": len(report["cdn_residuals_in_html"]),
        "external_asset_refs": len(report["external_asset_refs"]),
        "absolute_original_domain_assets": len(report["absolute_original_domain_assets"]),
        "absolute_original_domain_assets_missing": sum(1 for x in report["absolute_original_domain_assets"] if not x["local_ok"]),
        "css_js_missing": len(report["css_js"]["missing_css_asset_refs"]),
        "css_js_cdn_hits": len(report["css_js"]["cdn_hits_css_js"]),
        "raw_integrity_mismatches": len(raw_mismatch),
        "unused_media_files": len(unused_media),
        "page_content_issue_pages": {u: c["issues"] for u, c in comparisons.items() if c["issues"]},
    }
    out = ROOT / "tools" / "verify-report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2, ensure_ascii=False))
    if report["missing_local_refs"]:
        print("MISSING:", json.dumps(report["missing_local_refs"][:10], indent=2, ensure_ascii=False))
    if report["cdn_residuals_in_html"]:
        print("CDN:", json.dumps(report["cdn_residuals_in_html"][:10], indent=2, ensure_ascii=False))
    if report["css_js"]["missing_css_asset_refs"]:
        print("CSS MISSING:", json.dumps(report["css_js"]["missing_css_asset_refs"][:10], indent=2, ensure_ascii=False))
    ok = (
        report["summary"]["total_local_missing_refs"] == 0
        and report["summary"]["cdn_residuals_in_html"] == 0
        and report["summary"]["css_js_missing"] == 0
        and report["summary"]["css_js_cdn_hits"] == 0
        and report["summary"]["raw_integrity_mismatches"] == 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
