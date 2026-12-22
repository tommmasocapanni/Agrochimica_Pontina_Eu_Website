# Sito Agrochimica Pontina — copia statica locale

Copia locale completa e funzionante del sito pubblico <https://www.agrochimicapontina.eu/>,
recuperata da Webflow e ripulita dalle dipendenze runtime dai CDN Webflow/Google.
Il sito è statico, senza framework: il sorgente è in `site/`.
Per GitHub Pages il workflow prepara un artefatto derivato `_site/` con `tools/build_pages.py`
(adatta i percorsi al base path e gestisce indicizzazione/robots/sitemap), senza modificare `site/`.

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

Per testare un artefatto creato da `build_pages.py` come su GitHub Pages (mount sotto
`/NOME_REPOSITORY` e redirect 301 alle directory con slash finale):

```bash
python3 tools/serve.py --site _site --base-path /NOME_REPOSITORY --pages --port 8099
# → http://127.0.0.1:8099/NOME_REPOSITORY/
```

> Nota: `python3 -m http.server -d site` funziona per la maggior parte delle risorse,
> ma redirecta `/azienda` → `/azienda/`. Per verificare gli URL originali senza redirect usare `tools/serve.py`
> senza `--pages`.

## Struttura del repository

```text
.github/workflows/pages.yml  Workflow GitHub Actions: build da site/ + deploy GitHub Pages
site/                        Sorgente statico (unica cartella pubblicata dal workflow)
  index.html                 Home
  <pagina>/index.html        Pagine con URL puliti (/azienda, /servizi, /service/..., /servizi/..., ...)
  404.html                   Pagina 404 personalizzata
  robots.txt, sitemap.xml
  assets/
    css/                     CSS Webflow riscritto con URL locali
    js/                      Runtime Webflow, script pagine, guardia form statico
    vendor/                  jQuery 3.5.1, GSAP 3.15 (gsap, ScrollTrigger, SplitText)
    media/                   Immagini, SVG, video, poster (nomi resi web-safe)
    fonts/                   Font Google self-hosted + licenze OFL
original/                    Copia RAW byte-per-byte dei file scaricati + manifest.json (non pubblicata)
  site/                      HTML, robots.txt, sitemap.xml originali
  cdn/                       Asset CDN originali (CSS, JS, immagini, video)
  fonts/                     CSS e file font originali da Google Fonts
  manifest.json              URL, status, tipo, dimensione, sha256, percorso raw
tools/                       Strumenti di mirror, build e verifica (non pubblicati)
  mirror_site.py             Crawler/mirror + localizzazione (richiede venv)
  build_pages.py             Build artefatto _site/ per GitHub Pages (solo stdlib)
  serve.py                   Server statico locale (solo stdlib), opzioni --site/--base-path/--pages
  verify_site.py             Verifica statica di link, risorse, metadati, integrità raw
  verify_browser.mjs         Verifica runtime Playwright desktop/mobile
  requirements.txt           Dipendenze Python per mirror/verifica statica
  package.json               Dipendenza dev Playwright per verifica browser
  *.json                     Report e manifest generati dalle verifiche
MIGRATION.md                 Inventario, dipendenze, problemi, attività residue
_site/                       Artefatto generato dalla build (ignorato da Git, non committare)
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
Lo script accetta `--base URL` (anche con base path, es. `http://127.0.0.1:8099/NOME_REPOSITORY`),
`--report percorso.json` per non sovrascrivere il report e `--screenshots`.

### Verifica dell'artefatto Pages in locale

Anteprima con base path `/NOME_REPOSITORY`, meta `noindex, nofollow` su tutte le pagine e `robots.txt` scansionabile (`base_url` su host `*.github.io`):

```bash
rm -rf _site
python3 tools/build_pages.py --source site --output _site \
  --base-path /NOME_REPOSITORY \
  --base-url https://UTENTE.github.io/NOME_REPOSITORY
python3 tools/serve.py --site _site --base-path /NOME_REPOSITORY --pages --port 8099
```

In un altro terminale:

```bash
curl -sI http://127.0.0.1:8099/NOME_REPOSITORY/azienda    # 301 → .../azienda/
curl -sI http://127.0.0.1:8099/NOME_REPOSITORY/azienda/   # 200
curl -s  http://127.0.0.1:8099/NOME_REPOSITORY/robots.txt # Sitemap anteprima, nessun Disallow
curl -s  http://127.0.0.1:8099/NOME_REPOSITORY/ | grep -o '<meta name="robots"[^>]*>' # noindex, nofollow
cd tools && CHROMIUM_PATH="/percorso/Google Chrome for Testing" \
  node verify_browser.mjs --base http://127.0.0.1:8099/NOME_REPOSITORY \
  --report /tmp/browser-report-pages-preview.json
```

Produzione (dominio personalizzato, base path vuoto e indicizzabile):

```bash
python3 tools/build_pages.py --source site --output _site \
  --base-path "" --base-url https://www.agrochimicapontina.eu
python3 tools/serve.py --site _site --pages --port 8098
# → http://127.0.0.1:8098/ (link/asset root-relative)
```

La modalità è `auto`: `*.github.io` → anteprima; qualsiasi altro host (dominio personalizzato) →
produzione. `--mode preview|production` forza il comportamento. Lo script verifica anche che
`--base-path` corrisponda al percorso di `--base-url` e valida l'artefatto (href/asset prefissati,
template `%2Fassets%2F`, meta `noindex,nofollow` in anteprima senza `Disallow` in `robots.txt`,
produzione senza meta noindex e con `robots.txt`/sitemap sul dominio) prima dell'upload.

Test automatici del build (`unittest`, solo stdlib):

```bash
python3 -m unittest tools/test_build_pages.py -v
```

I test verificano che l'anteprima abbia `noindex, nofollow` su tutte le pagine e `robots.txt`
senza `Disallow` (scansione consentita, `Sitemap` all'anteprima), che la produzione sul dominio
personalizzato resti indicizzabile e che un `Disallow` nell'anteprima faccia fallire la validazione.

## Deploy su GitHub Pages (workflow)

Il workflow `.github/workflows/pages.yml` pubblica **esclusivamente l'artefatto generato da `site/`**:
`original/`, `tools/`, `README.md` e `MIGRATION.md` non vengono caricati su Pages.
GitHub Pages Free richiede in pratica un repository pubblico: tutto il contenuto versionato
(quindi anche `original/` e `tools/`) sarà visibile nel repository, anche se non servito dal sito.

### Attivazione (una volta)

1. Creare il repository su GitHub e caricare questo progetto sul branch `main` (senza modificare
   DNS, account Webflow o sito pubblico).
2. Nel repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
   Non scegliere "Deploy from a branch": il workflow genera già l'artefatto.
3. Se il primo run parte prima dell'attivazione e fallisce in `configure-pages`, abilitare Pages e
   rilanciare: **Actions → Deploy sito su GitHub Pages → Run workflow**
   (oppure effettuare un push che tocchi `site/`, `tools/build_pages.py` o il workflow).
4. L'URL dell'anteprima è `https://UTENTE.github.io/NOME_REPOSITORY/` (visibile nel job `deploy`
   e nell'Environment `github-pages`).

Il workflow si attiva su push a `main` limitatamente a `site/**`, `tools/build_pages.py` e
`.github/workflows/pages.yml`, oltre a `workflow_dispatch`. Il job `build` esegue checkout,
setup Python, `actions/configure-pages@v6` (che fornisce `base_path` e `base_url` correnti),
`tools/build_pages.py`, e carica `_site` con `actions/upload-pages-artifact@v5` (incluso `.nojekyll`);
il job `deploy` usa `actions/deploy-pages@v5` con i soli permessi `pages: write` e `id-token: write`.

### Anteprima `*.github.io` vs dominio personalizzato

| Situazione in Settings → Pages | `base_path` | Cosa genera/fa `build_pages.py` |
|---|---|---|
| Project site `UTENTE.github.io/NOME_REPOSITORY` (o org/user site `UTENTE.github.io`) | `/NOME_REPOSITORY` (o vuoto) | **Anteprima noindex**: prefissa asset e link root-relative con il base path; `<meta name="robots" content="noindex, nofollow">` in tutte le 24 pagine HTML; `robots.txt` senza `Disallow` (scansione consentita) e `Sitemap` all'anteprima, così i crawler possono leggere il meta noindex; `sitemap.xml` e URL SEO assoluti (`og:image`, `twitter:image`, JSON-LD) puntano all'origine di anteprima; link interni con slash finale. |
| Dominio personalizzato configurato (es. `www.agrochimicapontina.eu`) | vuoto | **Produzione indicizzabile**: nessun prefisso (asset/link già root-relative); nessun meta noindex; `robots.txt` senza blocchi e con `Sitemap: https://<dominio>/sitemap.xml`; sitemap e URL SEO assoluti puntano al dominio configurato; link interni con slash finale. |

Note operative:

- **Dopo aver collegato un dominio personalizzato è necessario rilanciare il workflow**
  (`workflow_dispatch` o un push): l'artefatto va rigenerato senza base path `/NOME_REPOSITORY` e
  in modalità produzione. Finché non viene rilanciato, il vecchio artefatto avrebbe link sotto il
  base path del project site.
- Il workflow non crea né modifica `CNAME`: con Source = GitHub Actions il dominio si imposta solo
  da **Settings → Pages → Custom domain** (azione non eseguita in questa fase). Per il futuro:
  configurare il dominio in Pages, creare i record DNS richiesti (CNAME per `www` verso
  `UTENTE.github.io`, oppure A/AAAA per l'apex), attendere HTTPS e rilanciare il workflow.
  GitHub Pages reindirizza automaticamente l'altra variante (`www`/apex) se i DNS sono configurati.
- Il sito originale non aveva canonical né `og:url`: non ne sono stati aggiunti. I meta assoluti
  esistenti vengono riscritti dal build verso l'origine di deploy (anteprima o dominio); in
  anteprima restano comunque coperti dal meta `noindex, nofollow`. Il `robots.txt` dell'anteprima
  **non** blocca la scansione: un `Disallow` impedirebbe ai crawler di leggere il meta noindex.
- **Compatibilità URL originali**: GitHub Pages serve `pagina/index.html` all'URL con slash finale;
  richieste come `/azienda`, `/contatti`, `/service/amianto` (senza slash) ricevono un redirect
  `301` alla forma con `/` e poi `200`. I link interni e la sitemap generati usano già lo slash
  finale per evitare redirect intermedi; i vecchi URL senza slash restano compatibili come redirect.
  La pagina 404 personalizzata è servita per gli URL inesistenti (anche sotto `/NOME_REPOSITORY/`).

### Limiti GitHub Pages Free e condizioni d'uso

- Attuale artefatto: ~281 file, ~58,5 MB (56 MiB circa) — sotto il limite consigliato di 1 GB per il
  repository sorgente e il limite di 1 GB per il sito pubblicato. Il repository completo (~113 MB)
  resta ampio margine.
- Limite di banda morbido: 100 GB/mese; timeout deploy: 10 minuti. Il limite morbido di 10 build/ora
  non si applica ai siti pubblicati con un workflow GitHub Actions personalizzato, ma possono
  applicarsi rate limit generali. Un sito con video/immagini pesanti (~16 MB di video e ~37 MB di
  immagini) può consumare banda rapidamente se molto visitato.
- **Termini d'uso**: GitHub Pages non è destinato né consentito come hosting gratuito per siti
  commerciali/attività d'impresa. Per un sito aziendale pubblico valutare un hosting dedicato prima
  di collegare il dominio; GitHub Pages Free è adatto come anteprima/verifica tecnica. Non è un
  parere legale.
- Il repository pubblico espone tutto il codice e i file versionati; prima del push verificare di
  non aggiungere credenziali o dati riservati (la site key reCAPTCHA pubblica dell'originale è stata
  rimossa da `site/`; nessuna credenziale è presente nella copia locale).

## Altri hosting futuri

Se in futuro si sceglie un hosting diverso da GitHub Pages, pubblicare **solo il contenuto di `site/`**
(o l'artefatto equivalente) senza `original/`, `tools/` e `.venv/`; per URL puliti servire
`percorso/index.html` senza redirect oppure accettare il 301 a `/percorso/`; mantenere `404.html`,
`.nojekyll`/configurazione equivalente e i MIME type per `.avif`, `.webp`, `.woff2`, `.mp4`, `.webm`.
Il form di contatto resta senza backend finché non viene integrato un servizio dedicato.

## Ricostruire il mirror dai sorgenti pubblici

Solo se serve ri-scaricare il sito pubblico (attenzione: sovrascrive `original/` e `site/` e
perde eventuali modifiche manuali; effettua richieste moderate e sequenziali, non invia form):

```bash
.venv/bin/python tools/mirror_site.py
```

Lo script salva prima la copia raw, scarica CSS/JS/immagini/video/font dai CDN pubblici,
riscrive i riferimenti verso `/assets/...`, self-hosta i font Google, rimuove loader WebFont e
reCAPTCHA esterno e inserisce la guardia statica sul form di contatto.
