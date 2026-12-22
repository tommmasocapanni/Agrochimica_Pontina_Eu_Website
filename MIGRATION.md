# Migrazione Agrochimica Pontina da Webflow a hosting statico

Data recupero: 2026-12-22
Sorgente: <https://www.agrochimicapontina.eu/> (pubblicazione Webflow: `Mon Jun 22 2026 09:23:10 GMT+0000`)
Stato: copia locale completa e funzionante, **non pubblicata**, DNS/account Webflow/sito pubblico non modificati.

---

## 1. Inventario pagine

24 file HTML in `site/` (23 pagine pubbliche + 404). La copia raw byte-per-byte corrispondente è in `original/site/`.

| URL originale | File locale | Titolo | Tipo / note | Sitemap | Meta description | H1 |
|---|---|---|---|---|---|---|
| `/` | `site/index.html` | Laboratorio Analisi Chimiche, Microbiologiche & Ambientali \| Agrochimica Pontina | Home statica, 3 video background, JSON-LD | Sì | Sì | No (nell'originale) |
| `/azienda` | `site/azienda/index.html` | Azienda \| Agrochimica Pontina | Pagina statica | Sì | **No (nell'originale)** | No |
| `/servizi` | `site/servizi/index.html` | I Nostri Servizi \| Agrochimica Pontina | Lista CMS con 8 tab/filtri e 29 card CMS | Sì | **No (nell'originale)** | Sì |
| `/analisi-chimiche-e-microbiologiche` | `site/analisi-chimiche-e-microbiologiche/index.html` | I Nostri Laboratori \| Agrochimica Pontina | Pagina statica + gallery CMS | Sì | Sì | No |
| `/aua` | `site/aua/index.html` | A.U.A. - Autorizzazione Unica Ambientale \| Agrochimica Pontina | Pagina statica + gallery CMS | Sì | Sì | No |
| `/contatti` | `site/contatti/index.html` | Contact - Renewable energy Template | Contatti + form (backend non attivo) | Sì | Sì | Sì |
| `/servizi/acustica-ambientale` | `site/servizi/acustica-ambientale/index.html` | Acustica Ambientale | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/analisi-acqua` | `site/servizi/analisi-acqua/index.html` | Analisi Acqua | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/autorizzazioni-aua` | `site/servizi/autorizzazioni-aua/index.html` | Autorizzazioni AUA | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/gestione-rifiuti` | `site/servizi/gestione-rifiuti/index.html` | Gestione Rifiuti | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/impianti-depurazione` | `site/servizi/impianti-depurazione/index.html` | Impianti Depurazione | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/terre-e-rocce` | `site/servizi/terre-e-rocce/index.html` | Terre e Rocce | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/servizi/valutazione-amianto` | `site/servizi/valutazione-amianto/index.html` | Valutazione Amianto | Pagina CMS categoria/servizio | Sì | Sì | Sì |
| `/service/acustica-ambientale` | `site/service/acustica-ambientale/index.html` | Acustica Ambientale | Pagina CMS servizio | Sì | Sì | Sì |
| `/service/amianto` | `site/service/amianto/index.html` | Amianto | Pagina CMS servizio | Sì | Sì | Sì (2) |
| `/service/fonometria-e-vibrazioni` | `site/service/fonometria-e-vibrazioni/index.html` | Fonometria e Vibrazioni | Pagina CMS servizio | Sì | Sì | Sì |
| `/service/impianti-di-prima-pioggia` | `site/service/impianti-di-prima-pioggia/index.html` | Impianti di Prima Pioggia | Pagina CMS servizio | Sì | Sì | Sì |
| `/service/impianti-di-trattamento-acque-reflue-industriali` | `site/service/impianti-di-trattamento-acque-reflue-industriali/index.html` | Impianti di Trattamento Acque Reflue Industriali | Pagina CMS servizio | Sì | Sì | Sì |
| `/service/progettazione-costruzione-e-gestione-di-impianti-di-depurazione` | `site/service/progettazione-costruzione-e-gestione-di-impianti-di-depurazione/index.html` | Progettazione, Costruzione e Gestione di Impianti di Depurazione | Pagina CMS servizio | Sì | Sì | Sì |
| `/service/sicurezza-sul-lavoro` | `site/service/sicurezza-sul-lavoro/index.html` | Sicurezza sul lavoro | Pagina CMS servizio | Sì | Sì | Sì (2) |
| `/service/terreni-agricoli` | `site/service/terreni-agricoli/index.html` | Terreni Agricoli | Pagina CMS servizio | Sì | Sì | Sì |
| `/informazioni-legali` | `site/informazioni-legali/index.html` | Informazioni Legali | Link footer, non in sitemap | No | **No (nell'originale)** | No |
| `/privacypolicy` | `site/privacypolicy/index.html` | PrivacyPolicy | Privacy e Cookie Policy, non in sitemap | No | **No (nell'originale)** | Sì (15 heading) |
| `/404.html` (qualsiasi URL inesistente) | `site/404.html` | Not Found - Renewable energy Template | 404 personalizzata | No | Sì (template) | No |

Note inventario:

- `robots.txt` e `sitemap.xml` originali sono preservati in `site/` (21 URL in sitemap, tutti con URL originali `https://www.agrochimicapontina.eu/...`).
- I link interne, i testi, gli alt text, i metadati e la struttura DOM sono stati preservati; il confronto automatico raw → locale non segnala differenze di contenuto su nessuna pagina, salvo i link rotti della 404 corretti (vedi §4).
- **Canonical**: il sito originale non contiene tag `<link rel="canonical">` né `og:url` su nessuna pagina; non ne sono stati inventati di nuovi.
- **Link interni**: tutte le pagine principali (header/footer) linkano `/`, `/azienda`, `/analisi-chimiche-e-microbiologiche`, `/aua`, `/servizi`, `/contatti`, `/informazioni-legali`, `/privacypolicy`.
- **Pagine orfane**: le 7 pagine `/servizi/*` e le 8 pagine `/service/*` sono in `sitemap.xml` e funzionano, ma **non hanno link in ingresso** da altre pagine. In `/servizi` le 29 card del CMS hanno tutte `href="#"` (78 occorrenze complessive di `href="#"` nella pagina, template originale). È un comportamento originale, non introdotto dalla migrazione.

### Contenuti CMS preservati

- `/servizi`: 29 elementi CMS pubblicati, distribuiti negli 8 tab/filtri Webflow (funzionanti lato client, verificati via browser):

| Tab / filtro | `data-w-tab` | Card |
|---|---|---|
| Tutti i Servizi (tab fittizio/placeholder) | `fake` | 7 |
| Altri Servizi (tab attivo di default) | `Altri Servizi` | 8 |
| Servizi in Evidenza | `Tutti i servizi` | 7 |
| Analisi e Monitoraggi Ambientali | `Analisi e Monitoraggi Ambientali` | 2 |
| Dichiarazione di utilizzo delle terre | `Dichiarazione di utilizzo delle terre` | 2 |
| Sicurezza e valutazione del rischio | `Sicurezza e Valutazioni del rischio` | 1 |
| Impianti di trattamento acque reflue | `Impianti di trattamento acque reflue` | 1 |
| Autorizzazione Unica Ambientale | `Autorizzazioni` | 1 |

- Categorie CMS presenti nelle card: Autorizzazione Unica Ambientale, Analisi e Monitoraggi Ambientali, Dichiarazioni di utilizzo delle terre, Impianti di trattamento acque reflue, Sicurezza e Valutazione del rischio.
- Gallery CMS nelle pagine `/analisi-chimiche-e-microbiologiche`, `/aua`, `/servizi/*` e `/service/*`: immagini e configurazioni lightbox (`w-json`, template `text/x-wf-template`) preservate e localizzate.
- I contenuti CMS sono statici: eventuali modifiche future richiedono di modificare l'HTML o rieseguire il mirror/gestire un CMS headless.

---

## 2. Inventario risorse e dipendenze

### Copia raw

`original/` contiene i byte originali intatti (verificati con SHA-256 da `tools/verify_site.py`):

- 24 pagine HTML raw (`original/site/`)
- 220 risorse CDN (`original/cdn/`): 54,95 MB
- 28 file font + CSS Google Fonts originale (`original/fonts/`)
- `original/manifest.json` con URL, status HTTP, content-type, dimensione, sha256, percorso raw e percorso locale
- `tools/assets-manifest.json` con mappa URL CDN → risorsa locale

### Asset locali (`site/assets/`)

| Tipo | File | Dimensione |
|---|---:|---:|
| Immagini WebP | 138 | 25,30 MB |
| Video WebM | 4 | 10,34 MB |
| Immagini PNG | 10 | 6,06 MB |
| Video MP4 | 4 | 5,84 MB |
| Immagini AVIF | 22 | 5,59 MB |
| JavaScript (Webflow, jQuery, GSAP, guardia) | 16 | 1,14 MB |
| Immagini SVG | 18 | 0,29 MB |
| Immagini JPEG | 7 | 0,26 MB |
| CSS Webflow | 1 | 0,14 MB |
| Font WOFF2 self-hosted (3 famiglie) | 28 | 0,28 MB |
| **Totale asset** | **248** | **~55,3 MB** |

Nomi file locali resi web-safe (hash breve + nome sanificato) per evitare problemi con spazi, `%20`, `%2F` e parentesi nei CDN Webflow.

### Dipendenze localizzate

| Dipendenza originale | Stato locale |
|---|---|
| CSS Webflow `cdn.prod.website-files.com/.../css/agrochimica-pontina.webflow.shared.922f4994a.css` | `/assets/css/...` con `url()` riscritti verso `/assets/media/...` |
| Runtime e script pagina Webflow (`webflow.schunk.*.js`, `webflow.<hash>.js`) | `/assets/js/...` (tutti gli script usati dalle pagine scaricati) |
| jQuery 3.5.1 da CloudFront | `/assets/vendor/jquery/jquery-3.5.1.min.dc5e7f18c8.js` |
| GSAP 3.15 + ScrollTrigger + SplitText da CDN Webflow | `/assets/vendor/gsap/` |
| Google Fonts (Lato, Instrument Sans, Manrope) via `webfont.js` + `fonts.googleapis.com/gstatic.com` | Self-hosted in `/assets/fonts/fonts.css` + 28 `.woff2`; licenze SIL OFL in `site/assets/fonts/licenses/`; loader `webfont.js` e preconnect rimossi |
| Immagini/video/SVG/poster (inclusi `srcset`, `style`, `og:image`, JSON-LD, lightbox `w-json`, template percent-encoded `text/x-wf-template`) | `/assets/media/...` (URL SEO assoluti `https://www.agrochimicapontina.eu/assets/...` solo in `og:image`, `twitter:image`, JSON-LD) |
| `d3e54v103j8qbb.cloudfront.net/img/background-image.svg` e icone badge Webflow | `/assets/media/...` |
| Placeholder Webflow `plugins/Basic/assets/placeholder.60f9b1840c.svg` (403 anche sul sito pubblico, usato in template CMS nascosti) | `/assets/media/webflow-placeholder.svg` trasparente locale |
| Google reCAPTCHA (`www.google.com/recaptcha/api.js`, iframe, widget) | **Rimosso** da tutte le pagine (dipendenza backend/Google non necessaria in statico) |
| Attributi `integrity` SRI e `crossorigin` su CSS/JS | Rimossi perché i file locali sono riscritti / same-origin |

### Dipendenze esterne residue

- **Richieste di rete a runtime**: verificate con Playwright su tutte le pagine desktop/mobile → **0 richieste esterne**. Tutto è servito da `127.0.0.1`.
- **Stringhe/endpoint presenti nel runtime Webflow JS ma non chiamati durante la navigazione normale**: `https://webflow.com/api/v1/form/`, `https://formdata.webflow.com`, `https://challenges.cloudflare.com/turnstile/v0/api.js`, `https://editor-api.webflow.com`, `https://webflow.com/site/third-party-cookie-check.html`, URL badge/designer. Sono codice del runtime Webflow; l'invio form è bloccato dalla guardia locale (nessuna richiesta parte). Il modulo Turnstile non è configurato nel sito originale.
- **Link esterni nei contenuti** (non risorse caricate, lasciati invariati): `dependancestudio.com`, profili social (Facebook, Instagram, LinkedIn, X), Google Maps, link informativi cookie (Mozilla, Google, Microsoft, Apple, youronlinechoices), `schema.org` nel JSON-LD.

### Licenze / note legali

- Font Lato, Manrope, Instrument Sans: SIL Open Font License 1.1; testi licenza inclusi in `site/assets/fonts/licenses/`.
- jQuery 3.5.1: licenza MIT (header nel file).
- GSAP 3.15 / ScrollTrigger / SplitText: header `GreenSock standard license` (`https://gsap.com/standard-license`); verificare le condizioni d'uso per il proprio caso.
- Runtime/CSS generati da Webflow: file pubblici del sito dell'utente; verificare i termini Webflow applicabili all'uso fuori dall'hosting/Workspace Webflow (non è un parere legale). Nessun sistema di autenticazione o paywall è stato aggirato: sono stati scaricati solo file pubblici.
- Nessuna credenziale, token o dato privato è stato salvato nel repository. La site key reCAPTCHA era pubblica nel markup originale ed è stata rimossa insieme al widget.

---

## 3. Funzionalità che richiedono un backend

### Form di contatto — `/contatti` (**unica funzione backend**)

- Il form originale (`#email-form`) inviava via JavaScript Webflow a `https://webflow.com/api/v1/form/<site-id>` con validazione e reCAPTCHA Google.
- Nella copia statica:
  - tutti i campi, label, placeholder, opzioni del select e stile grafico sono preservati;
  - lo script esterno reCAPTCHA e il widget sono stati rimossi;
  - è stato aggiunto `site/assets/js/static-form-guard.js`: intercetta il `submit` in fase di capture, chiama `preventDefault()`/`stopImmediatePropagation()`, **non effettua alcuna richiesta di rete** e mostra un avviso locale (`.static-form-notice`): il modulo non è attivo nella copia statica e indica di usare email/telefono;
  - i blocchi originali `.w-form-done` (successo) e `.w-form-fail` restano nascosti: **nessun invio viene simulato come riuscito**.
- Test automatico superato: dopo compilazione con dati fittizi e click su “Contattaci” → 0 richieste di rete, avviso visibile, successo non mostrato, nessun errore console.
- Contatti alternativi già presenti in pagina: `info@agrochimicapontina.it`, `+39 069200194`.

Integrazione consigliata (a scelta, da configurare e testare in staging):

1. **Formspree / Getform / Basin**: aggiungere `action="https://..."` e `method="post"` al form, rimuovere `static-form-guard.js` (o adattarlo a mostrare esito reale), configurare notifica email; aggiungere consenso privacy e anti-spam (honeypot/Turnstile).
2. **Netlify Forms / Cloudflare Pages Forms/Functions**: aggiungere `data-netlify="true"` o una Function/Worker che valida i campi e invia via API email; non inserire credenziali nel frontend.
3. **Endpoint proprio**: POST a un backend con validazione server-side, rate limiting, protezione spam e gestione privacy.

In tutti i casi: aggiornare Privacy/Cookie Policy se si aggiungono servizi terzi (Formspree, Google, Cloudflare, ecc.) e verificare il consenso.

### Altre funzionalità

- **Nessun'altra funzione richiede backend**: non ci sono login, aree riservate, carrello/e-commerce, ricerca, commenti o database.
- Filtri/tab `/servizi`, menu mobile, lightbox, video, animazioni Webflow/GSAP, slider e formattazioni sono tutti client-side e funzionano in statico (verificato).
- I contenuti CMS non sono modificabili da un pannello in statico: servono modifica manuale/rebuild o un CMS esterno.

---

## 4. Modifiche, problemi rilevati e scelte effettuate

### Modifiche tecniche introdotte

1. Riscrittura URL CDN → `/assets/...` in HTML/CSS/JS, inclusi `srcset`, `style`, JSON-LD, configurazioni lightbox `w-json` e template Webflow percent-encoded (`text/x-wf-template`, con doppia codifica `%2520`).
2. Font Google scaricati e self-hosted con `@font-face` locale; rimossi `webfont.js`, `WebFont.load`, preconnect a fonts/CDN.
3. Rimozione reCAPTCHA (script su tutte le pagine + widget su `/contatti`) e inserimento avviso statico + guardia JS sul form.
4. Rimossi attributi `integrity`/`crossorigin` da CSS/JS locali (SRI non più valido dopo la riscrittura).
5. `og:image`, `twitter:image` e URL immagini in JSON-LD mantenuti assoluti verso `https://www.agrochimicapontina.eu/assets/...` per non degradare l'anteprima social/SEO; tutti gli altri URL sono root-relative locali.
6. Pagina 404: corretti i link rotti del template Webflow originale (`/templates/changelog`, `/templates/style-guide`, link `arvora.webflow.io`) verso pagine esistenti (`/azienda`, `/informazioni-legali`, `/servizi`, `/`).
7. Placeholder Webflow 403 sostituito con SVG trasparente locale.
8. Aggiunti `site/assets/js/static-form-guard.js` e stile minimale `.static-form-notice`; lo script guardia è caricato solo su `/contatti`.

### Problemi rilevati nel sito originale (preservati salvo dove indicato)

- **Form contatti senza backend utilizzabile in statico** e reCAPTCHA legato a Google/Webflow (risolto con blocco esplicito + avviso; richiede integrazione).
- **404 ancora template**: title `Not Found - Renewable energy Template`, contenuto/header da template, nessun H1. I link rotti sono stati corretti, ma la pagina andrebbe personalizzata.
- **Titolo `/contatti` da template**: `Contact - Renewable energy Template` (SEO debole, preservato per fedeltà).
- **SEO originale da migliorare**: nessun canonical/og:url; meta description mancante su `/azienda`, `/servizi`, `/informazioni-legali`, `/privacypolicy`; nessun H1 su `/`, `/azienda`, `/aua`, `/analisi-chimiche-e-microbiologiche`.
- **Card `/servizi` con `href="#"`** e 15 pagine CMS (`/service/*`, `/servizi/*`) orfane ma in sitemap.
- **Warning console GSAP** `GSAP target not found` presente anche sul sito live; non bloccante, lasciato invariato.
- **Peso video/immagini**: ~16 MB video + ~37 MB immagini; funziona in locale, valutare ottimizzazione per performance mobile.
- **Font**: le pagine legali usano Arial (come da CSS/template originale), non i font self-hosted; nessun errore di caricamento.

### Differenze visive attese

Confronto screenshot live vs locale (stessi viewport):
- `/servizi` desktop: screenshot full-page identico pixel per pixel; mobile stessa altezza e layout equivalente.
- Home desktop/mobile: stessa altezza full-page, layout e animazioni funzionanti; differenze solo su frame di video/animazioni catturati in istanti diversi.
- `/contatti`: pagina più corta di ~86 px desktop / ~122 px mobile per la rimozione del widget reCAPTCHA (78 px + margini/iframe); il resto del layout è invariato. L'avviso form è nascosto finché non si tenta l'invio.

---

## 5. Verifiche eseguite

### Crawling e integrità

- Richieste sequenziali con pausa (0,15 s), solo file pubblici; nessun invio form, nessun login, nessuna richiesta di prova al sito attivo oltre la copia pubblica.
- 24 pagine HTML, 220 risorse CDN, 28 font; 0 warning/errori di download.
- Copia raw: 0 mismatch SHA-256.

### Verifica statica (`tools/verify_site.py` → `tools/verify-report.json`)

- 24 pagine HTML analizzate
- 0 riferimenti locali mancanti
- 0 residui CDN in HTML/CSS/JS
- 0 risorse CSS/JS mancanti
- 0 asset media non utilizzati
- 0 mismatch integrità raw
- 22 riferimenti assoluti a `https://www.agrochimicapontina.eu/assets/...` in metadati SEO/JSON-LD, tutti esistenti in locale
- Confronto contenuti raw → locale: 0 differenze su 23 pagine; unica differenza attesa: link interni 404 corretti (23 → 26)

### Verifica browser (`tools/verify_browser.mjs` → `tools/browser-report.json`)

- **46 controlli pagina/viewport** (23 pagine × desktop 1440×900 + mobile 390×844): tutti superati
  - 0 errori console, 0 page error (unico warning: GSAP target not found, identico al live)
  - 0 richieste esterne, 0 richieste fallite, 0 risposte ≥400
  - 0 immagini rotte, video home (3) `readyState=4` e in riproduzione, font caricati
  - 0 overflow orizzontale mobile
  - 0 elementi animati rimasti invisibili dopo scroll
- **Test funzionali**:
  - Form contatti: invio bloccato, 0 richieste di rete, avviso visibile, successo/fail nascosti
  - Filtri `/servizi`: tutte le 8 tab cambiano pannello attivo con card e immagini valide
  - Menu mobile: apertura e chiusura (slide off-screen) funzionanti
  - 404 personalizzata: status 404, nessuna risorsa esterna/rotta
- Server locale testato su `/`, `/azienda`, `/servizi`, `/service/...`, asset CSS/font, `robots.txt`, `sitemap.xml`, URL inesistente 404.

---

## 6. Attività ancora necessarie / prossimi passi

Priorità consigliata:

1. **Form contatti**: scegliere il backend (Formspree/Netlify Forms/Cloudflare Function/API propria), implementarlo, testare in staging senza toccare il sito attivo, aggiornare privacy/cookie policy e anti-spam.
2. **Hosting e URL**: pubblicare solo `site/` su hosting statico; configurare URL puliti senza redirect (o decidere redirect 301 a trailing slash), HTTPS, redirect `www`/`non-www`, pagina 404, MIME e cache; **non** caricare `original/` e `tools/`.
3. **SEO**: valutare aggiunta canonical self-referencing e `og:url`, meta description per le 4 pagine mancanti, titolo proprio per `/contatti` e 404, H1 dove assente. Se si aggiungono canonical, farlo dopo aver deciso la forma URL definitiva.
4. **Collegamenti CMS**: collegare le card di `/servizi` alle pagine `/service/*` o `/servizi/*` (oggi `href="#"`), decidere se mantenere le pagine orfane e quali URL tenere; aggiornare eventualmente sitemap.
5. **404**: personalizzare contenuti/titolo e rimuovere definitivamente residui del template (es. menu dropdown template).
6. **Pulizia opzionale runtime Webflow**: rimuovere dal JS il modulo form e gli endpoint Webflow non usati solo se si rifà verifica completa di animazioni/tab/lightbox; allo stato attuale non sono chiamati e non generano richieste.
7. **Testing staging**: test su dispositivi reali (iOS/Android), Lighthouse/performance, accessibilità, verifica video su rete lenta, controllo indicizzazione dopo pubblicazione.
8. **Legale/licenze**: conservare licenze font OFL, verificare licenza GSAP e termini Webflow per il codice runtime pubblicato; aggiornare Privacy/Cookie Policy in base all'hosting e a eventuali nuovi servizi.
9. **Manutenzione**: non rieseguire `tools/mirror_site.py` dopo modifiche manuali a `site/` (sovrascrive la cartella); in futuro aggiornare direttamente `site/` o rieseguire il mirror consapevolmente e riconfrontare i report.
