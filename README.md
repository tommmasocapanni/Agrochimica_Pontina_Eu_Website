# Sito Agrochimica Pontina — copia statica locale

Copia locale completa e funzionante del sito pubblico <https://www.agrochimicapontina.eu/>,
recuperata da Webflow e ripulita dalle dipendenze runtime dai CDN Webflow/Google.
Nessun framework, nessuna build: il sito è nella cartella `site/` ed è pronto per un hosting statico.

## Avvio rapido

Serve solo Python 3 (nessuna dipendenza esterna per il server):

```bash
python3 tools/serve.py
```

Aprire <http://127.0.0.1:8080/>.

Opzioni utili:

```bash
python3 tools/serve.py --port 8081 --host 127.0.0.1
python3 tools/serve.py --verbose
```

`tools/serve.py` serve la cartella `site/`, gestisce gli URL puliti senza redirect
(`/azienda` → `site/azienda/index.html`), supporta `Range` per i video e restituisce
`site/404.html` con status 404.

> Nota: `python3 -m http.server -d site` funziona per la maggior parte delle risorse,
> ma redirecta `/azienda` → `/azienda/`. Per verificare gli URL originali senza redirect usare `tools/serve.py`.

## Struttura del repository

```text
site/                  Sito statico deployabile (unica cartella da pubblicare)
  index.html           Home
  <pagina>/index.html  Pagine con URL puliti (/azienda, /servizi, /service/..., /servizi/..., ...)
  404.html             Pagina 404 personalizzata
  robots.txt, sitemap.xml
  assets/
    css/               CSS Webflow riscritto con URL locali
    js/                Runtime Webflow, script pagine, guardia form statico
    vendor/            jQuery 3.5.1, GSAP 3.15 (gsap, ScrollTrigger, SplitText)
    media/             Immagini, SVG, video, poster (nomi resi web-safe)
    fonts/             Font Google self-hosted + licenze OFL
original/              Copia RAW byte-per-byte dei file scaricati + manifest.json
  site/                HTML, robots.txt, sitemap.xml originali
  cdn/                 Asset CDN originali (CSS, JS, immagini, video)
  fonts/               CSS e file font originali da Google Fonts
  manifest.json        URL, status, tipo, dimensione, sha256, percorso raw
tools/                 Strumenti di mirror e verifica (non da pubblicare)
  mirror_site.py       Crawler/mirror + localizzazione (richiede venv)
  serve.py             Server statico locale (solo stdlib)
  verify_site.py       Verifica statica di link, risorse, metadati, integrità raw
  verify_browser.mjs   Verifica runtime Playwright desktop/mobile
  requirements.txt     Dipendenze Python per mirror/verifica statica
  package.json         Dipendenza dev Playwright per verifica browser
  *.json               Report e manifest generati dalle verifiche
MIGRATION.md           Inventario, dipendenze, problemi, attività residue
```

## Verifiche

### Verifica statica (link, risorse, metadati, integrità copia raw)

```bash
python3 -m venv .venv
.venv/bin/pip install -r tools/requirements.txt
.venv/bin/python tools/verify_site.py
```

Esito atteso: `total_local_missing_refs: 0`, `cdn_residuals_in_html: 0`,
`css_js_missing: 0`, `raw_integrity_mismatches: 0`.
Il report completo viene scritto in `tools/verify-report.json`.

### Verifica browser desktop + mobile (Playwright)

Con il server locale attivo in un altro terminale:

```bash
cd tools
npm install
# opzionale se non si usa il browser scaricato da Playwright:
# CHROMIUM_PATH="/percorso/Google Chrome for Testing" node verify_browser.mjs
node verify_browser.mjs --screenshots
```

Verifica tutte le 23 pagine pubbliche in viewport desktop (1440×900) e mobile (390×844):
errori console, richieste esterne/fallite, risorse 404, immagini/video, font,
overflow orizzontale, animazioni bloccate, oltre a test funzionali su:
form contatti (invio bloccato), filtri `/servizi`, menu mobile, pagina 404.
Report in `tools/browser-report.json`, screenshot opzionali in `screenshots/` (ignorata da Git).

## Ricostruire il mirror dai sorgenti pubblici

Solo se serve ri-scaricare il sito pubblico (attenzione: sovrascrive `original/` e `site/` e
perde eventuali modifiche manuali; effettua richieste moderate e sequenziali, non invia form):

```bash
.venv/bin/python tools/mirror_site.py
```

Lo script salva prima la copia raw, scarica CSS/JS/immagini/video/font dai CDN pubblici,
riscrive i riferimenti verso `/assets/...`, self-hosta i font Google, rimuove loader WebFont e
reCAPTCHA esterno e inserisce la guardia statica sul form di contatto.

## Deploy su hosting statico (quando deciso)

1. Pubblicare **solo il contenuto di `site/`** (non `original/`, `tools/`, `.venv/`).
2. Configurare l'hosting in modo che `/percorso` serva `percorso/index.html` senza redirect
   (oppure accettare un redirect 301 a `/percorso/`; in tal caso valutare l'aggiunta di canonical).
3. Mantenere la pagina 404 (`404.html`) e i MIME type corretti per `.avif`, `.webp`, `.woff2`, `.mp4`, `.webm`.
4. Il sito è pensato per il dominio `www.agrochimicapontina.eu`: canonical assenti nell'originale,
   `og:image`/`twitter:image` e JSON-LD puntano in modo assoluto a `https://www.agrochimicapontina.eu/assets/...`.
5. **Il form di contatto non invia messaggi** finché non viene collegato a un backend (vedi `MIGRATION.md`).
6. DNS, sito pubblico e account Webflow non sono stati toccati.
