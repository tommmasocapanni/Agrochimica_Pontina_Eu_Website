#!/usr/bin/env node
/**
 * Verifica runtime della copia statica locale con Playwright (desktop + mobile).
 * Richiede il server locale attivo (python3 tools/serve.py) e `npm install` in tools/.
 *
 * Uso:
 *   node verify_browser.mjs [--base http://127.0.0.1:8080] [--report file.json] [--screenshots]
 * Variabili opzionali:
 *   CHROMIUM_PATH=/percorso/chrome
 */
import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const argValue = (flag) => (args.includes(flag) ? args[args.indexOf(flag) + 1] : undefined);
const BASE = (argValue('--base') || process.env.BASE_URL || 'http://127.0.0.1:8080').replace(/\/$/, '');
const REPORT_PATH = argValue('--report') ? path.resolve(process.cwd(), argValue('--report')) : path.join(__dirname, 'browser-report.json');
const BASE_PATH = new URL(BASE).pathname.replace(/\/$/, '');
const TAKE_SCREENSHOTS = args.includes('--screenshots');
const SHOTS_DIR = path.join(ROOT, 'screenshots');

const VIEWPORTS = {
  desktop: { viewport: { width: 1440, height: 900 } },
  mobile: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
};

async function getPagePaths() {
  const sitemap = await (await fetch(`${BASE}/sitemap.xml`)).text();
  const locs = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  const toRelative = (pathname) => {
    if (!pathname) return '/';
    if (BASE_PATH && pathname.startsWith(`${BASE_PATH}/`)) return pathname.slice(BASE_PATH.length);
    if (BASE_PATH && pathname === BASE_PATH) return '/';
    return pathname;
  };
  const paths = locs.map((u) => toRelative(new URL(u).pathname));
  for (const extra of ['/informazioni-legali', '/privacypolicy']) {
    if (!paths.includes(extra)) paths.push(extra);
  }
  return [...new Set(paths)];
}

async function scrollThrough(page) {
  await page.evaluate(async () => {
    const step = Math.max(450, Math.floor(window.innerHeight * 0.8));
    const h = () => Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
    for (let y = 0; y <= h(); y += step) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 60));
    }
    window.scrollTo(0, 0);
    await new Promise((r) => setTimeout(r, 150));
  });
}

function attachCollectors(page, opts = {}) {
  const data = {
    consoleErrors: [],
    consoleWarnings: [],
    pageErrors: [],
    externalRequests: [],
    failedRequests: [],
    badResponses: [],
    requests: [],
    documentStatus: null,
  };
  page.on('console', (m) => {
    if (m.type() === 'error') data.consoleErrors.push(m.text().slice(0, 300));
    else if (m.type() === 'warning') data.consoleWarnings.push(m.text().slice(0, 200));
  });
  page.on('pageerror', (e) => data.pageErrors.push(String(e.message).slice(0, 300)));
  page.on('request', (r) => {
    const u = new URL(r.url());
    if (!['127.0.0.1', 'localhost'].includes(u.hostname) && !['data:', 'blob:'].includes(u.protocol)) {
      data.externalRequests.push(`${r.method()} ${r.resourceType()} ${u.href.slice(0, 200)}`);
    }
    data.requests.push({ url: r.url(), method: r.method(), resourceType: r.resourceType() });
  });
  page.on('requestfailed', (r) => {
    const failure = r.failure()?.errorText || 'unknown';
    if (!failure.includes('ERR_ABORTED')) {
      data.failedRequests.push(`${failure} ${r.url().slice(-140)}`);
    }
  });
  page.on('response', (r) => {
    if (r.request().isNavigationRequest() && r.frame() === page.mainFrame()) {
      data.documentStatus = r.status();
    }
    if (r.status() >= 400) {
      if (opts.expectStatus && r.status() === opts.expectStatus && r.request().isNavigationRequest()) return;
      data.badResponses.push(`${r.status()} ${new URL(r.url()).pathname}`);
    }
  });
  return data;
}

async function inspectPage(page) {
  return await page.evaluate(() => {
    const imgs = [...document.images];
    const brokenImages = imgs
      .filter((i) => i.currentSrc && i.complete && i.naturalWidth === 0)
      .map((i) => i.currentSrc.split('/').pop());
    const visiblePendingImages = imgs
      .filter((i) => i.currentSrc && !i.complete && i.offsetParent !== null)
      .map((i) => i.currentSrc.split('/').pop());
    const videos = [...document.querySelectorAll('video')].map((v) => ({
      readyState: v.readyState,
      paused: v.paused,
      error: v.error ? v.error.code : null,
      currentSrc: (v.currentSrc || '').split('/').pop(),
      networkState: v.networkState,
    }));
    const hiddenAnimated = [...document.querySelectorAll('[data-w-id]')]
      .filter((e) => e.offsetParent !== null && parseFloat(getComputedStyle(e).opacity) < 0.05)
      .map((e) => String(e.className).slice(0, 60));
    const fontStatus = document.fonts.status;
    const loadedFonts = [...document.fonts].filter((f) => f.status === 'loaded').map((f) => `${f.family}:${f.weight}:${f.style}`);
    const bodyFont = getComputedStyle(document.body).fontFamily;
    const h1 = document.querySelector('h1');
    const h1Font = h1 ? getComputedStyle(h1).fontFamily : null;
    const title = document.title;
    const description = document.querySelector('meta[name="description"]')?.getAttribute('content') || null;
    const lang = document.documentElement.getAttribute('lang');
    const overflow = {
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 2,
    };
    const externalResourceNodes = [...document.querySelectorAll('script[src],link[href],img[src],source[src],video[poster]')]
      .map((e) => e.src || e.href)
      .filter((u) => /^https?:/i.test(u) && !/^https?:\/\/(127\.0\.0\.1|localhost)(:|\/)/.test(u));
    return {
      title, description, lang, bodyFont, h1Font,
      imagesTotal: imgs.length, brokenImages, visiblePendingImages,
      videos, hiddenAnimated,
      fonts: { status: fontStatus, loadedCount: loadedFonts.length, loaded: loadedFonts.slice(0, 12) },
      overflow,
      externalResourceNodes,
      hasCanonical: Boolean(document.querySelector('link[rel="canonical"]')),
    };
  });
}

async function main() {
  const executablePath = process.env.CHROMIUM_PATH || undefined;
  const browser = await chromium.launch({
    executablePath,
    headless: true,
    args: ['--autoplay-policy=no-user-gesture-required'],
  });
  const failures = [];
  const report = { baseUrl: BASE, generatedAt: new Date().toISOString(), pages: {}, functional: {}, screenshots: [] };
  const pagePaths = await getPagePaths();
  console.log(`Pagine da verificare (${pagePaths.length}): ${pagePaths.join(', ')}`);

  for (const [vpName, vpOpts] of Object.entries(VIEWPORTS)) {
    const ctx = await browser.newContext(vpOpts);
    for (const pagePath of pagePaths) {
      const page = await ctx.newPage();
      const client = await ctx.newCDPSession(page);
      await client.send('Network.setCacheDisabled', { cacheDisabled: true });
      const data = attachCollectors(page);
      const url = `${BASE}${pagePath}`;
      try {
        await page.goto(url, { waitUntil: 'load', timeout: 60000 });
        await page.waitForTimeout(900);
        await scrollThrough(page);
        await page.waitForTimeout(500);
        const info = await inspectPage(page);
        const key = `${vpName} ${pagePath}`;
        const result = { url, ...data, ...info };
        delete result.requests;
        report.pages[key] = result;

        const pFail = [];
        if (data.documentStatus !== 200) pFail.push(`status documento ${data.documentStatus}`);
        if (data.consoleErrors.length) pFail.push(`console errors: ${data.consoleErrors.join(' | ')}`);
        if (data.pageErrors.length) pFail.push(`page errors: ${data.pageErrors.join(' | ')}`);
        if (data.externalRequests.length) pFail.push(`richieste esterne: ${data.externalRequests.join(' | ')}`);
        if (data.failedRequests.length) pFail.push(`richieste fallite: ${data.failedRequests.join(' | ')}`);
        if (data.badResponses.length) pFail.push(`risposte >=400: ${data.badResponses.join(' | ')}`);
        if (info.brokenImages.length) pFail.push(`immagini rotte: ${info.brokenImages.join(' | ')}`);
        if (info.videos.some((v) => v.error)) pFail.push('video in errore');
        if (info.externalResourceNodes.length) pFail.push(`nodi risorsa esterni: ${info.externalResourceNodes.join(' | ')}`);
        if (info.fonts.status !== 'loaded') pFail.push(`font non caricati (${info.fonts.status})`);
        if (!info.title) pFail.push('title mancante');
        // La presenza/uguaglianza della meta description rispetto all'originale è verificata da verify_site.py
        // (alcune pagine originali non la contengono).
        if (vpName === 'mobile' && info.overflow.horizontalOverflow) {
          pFail.push(`overflow orizzontale mobile ${info.overflow.scrollWidth}>${info.overflow.innerWidth}`);
        }
        if (info.hiddenAnimated.length) pFail.push(`elementi animati ancora invisibili: ${info.hiddenAnimated.join(', ')}`);
        if (pFail.length) {
          failures.push({ page: key, issues: pFail });
          console.log(`[FAIL] ${key}: ${pFail.join(' ;; ')}`);
        } else {
          console.log(`[ OK ] ${key} (img ${info.imagesTotal}, video ${info.videos.length}, font ${info.fonts.loadedCount})`);
        }

        if (TAKE_SCREENSHOTS && ['/', '/servizi', '/contatti', '/azienda', '/service/amianto'].includes(pagePath)) {
          fs.mkdirSync(SHOTS_DIR, { recursive: true });
          const fname = `${vpName === 'desktop' ? 'desktop' : 'mobile'}${pagePath.replace(/\//g, '_') || '_home'}.png`;
          const out = path.join(SHOTS_DIR, fname);
          await page.screenshot({ path: out, fullPage: true });
          report.screenshots.push(path.relative(ROOT, out));
        }
      } catch (e) {
        failures.push({ page: `${vpName} ${pagePath}`, issues: [`eccezione: ${e.message}`] });
        console.log(`[FAIL] ${vpName} ${pagePath}: eccezione ${e.message}`);
      } finally {
        await page.close();
      }
    }
    await ctx.close();
  }

  // --- Test funzionali ---

  // 1) Form contatti: nessun invio, avviso locale visibile, nessuna richiesta di rete
  {
    const ctx = await browser.newContext(VIEWPORTS.desktop);
    const page = await ctx.newPage();
    const data = attachCollectors(page);
    await page.goto(`${BASE}/contatti`, { waitUntil: 'load' });
    await page.waitForTimeout(700);
    await page.fill('#Nome', 'Test Verifica Locale');
    await page.fill('#E-Mail', 'verifica@example.invalid');
    await page.fill('#Numero-di-Telefono', '0000000000');
    await page.selectOption('#servizio', 'Analisi Chimiche');
    await page.fill('#Messaggio', 'Test locale: nessun invio reale.');
    await page.locator('input[type=submit]').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    const before = data.requests.length;
    await page.click('input[type=submit]');
    await page.waitForTimeout(700);
    const after = data.requests.slice(before);
    const state = await page.evaluate(() => {
      const notice = document.querySelector('.static-form-notice');
      const done = document.querySelector('.w-form-done');
      const fail = document.querySelector('.w-form-fail');
      return {
        noticeVisible: notice ? !notice.hidden && getComputedStyle(notice).display !== 'none' : false,
        noticeText: notice ? notice.innerText : null,
        successVisible: done ? getComputedStyle(done).display !== 'none' : null,
        failVisible: fail ? getComputedStyle(fail).display !== 'none' : null,
        submitDisabled: document.querySelector('input[type=submit]').disabled,
      };
    });
    const ok = after.length === 0 && state.noticeVisible && !state.successVisible && !state.failVisible
      && data.consoleErrors.length === 0 && data.pageErrors.length === 0 && data.externalRequests.length === 0;
    report.functional.formGuard = { ok, requestsAfterSubmit: after, state, consoleErrors: data.consoleErrors, pageErrors: data.pageErrors, externalRequests: data.externalRequests };
    console.log(ok ? '[ OK ] form contatti: invio bloccato, avviso visibile, 0 richieste' : `[FAIL] form contatti: ${JSON.stringify(report.functional.formGuard)}`);
    if (!ok) failures.push({ page: 'functional form', issues: ['form guard'] });
    await ctx.close();
  }

  // 2) Filtri /servizi: tutte le tab cambiano pannello attivo e mostrano card
  {
    const ctx = await browser.newContext(VIEWPORTS.desktop);
    const page = await ctx.newPage();
    const data = attachCollectors(page);
    await page.goto(`${BASE}/servizi`, { waitUntil: 'load' });
    await page.waitForTimeout(900);
    const tabs = page.locator('.tabs .w-tab-menu .tag-link');
    const n = await tabs.count();
    const results = [];
    let tabsOk = true;
    for (let i = 0; i < n; i++) {
      const t = tabs.nth(i);
      const label = (await t.innerText()).trim();
      const expectedTab = await t.getAttribute('data-w-tab');
      await t.evaluate((el) => el.click());
      await page.waitForTimeout(600);
      const state = await page.evaluate(() => {
        const activeLink = document.querySelector('.w-tab-link.w--current');
        const panes = [...document.querySelectorAll('.w-tab-pane')];
        const activePane = panes.find((p) => p.classList.contains('w--tab-active'));
        return {
          activeLinkTab: activeLink ? activeLink.getAttribute('data-w-tab') : null,
          activeLinkLabel: activeLink ? activeLink.innerText.trim() : null,
          activePaneItems: activePane ? activePane.querySelectorAll('.blog-item').length : 0,
          activePaneVisible: activePane ? activePane.offsetParent !== null : false,
          activePaneImagesBroken: activePane ? [...activePane.querySelectorAll('img')].filter((i) => i.complete && i.currentSrc && i.naturalWidth === 0).length : 0,
          visibleBlogItems: [...document.querySelectorAll('.w-tab-pane.w--tab-active .blog-item')].length,
        };
      });
      const ok = state.activeLinkTab === expectedTab && state.activePaneVisible && state.activePaneItems > 0 && state.visibleBlogItems > 0 && state.activePaneImagesBroken === 0;
      if (!ok) tabsOk = false;
      results.push({ index: i, label, expectedTab, ok, ...state });
    }
    const ok = tabsOk && n >= 8 && data.consoleErrors.length === 0 && data.externalRequests.length === 0;
    report.functional.serviziTabs = { ok, tabCount: n, results, consoleErrors: data.consoleErrors, externalRequests: data.externalRequests };
    console.log(ok ? `[ OK ] filtri /servizi: ${n} tab verificate` : `[FAIL] filtri /servizi: ${JSON.stringify(results.filter((r) => !r.ok))}`);
    if (!ok) failures.push({ page: 'functional tabs', issues: ['tab servizi'] });
    await ctx.close();
  }

  // 3) Menu mobile (offcanvas) apertura/chiusura
  {
    const ctx = await browser.newContext(VIEWPORTS.mobile);
    const page = await ctx.newPage();
    const data = attachCollectors(page);
    await page.goto(`${BASE}/`, { waitUntil: 'load' });
    await page.waitForTimeout(900);
    const before = await page.evaluate(() => {
      const e = document.querySelector('.offcanvas-main');
      return { display: e ? getComputedStyle(e).display : null };
    });
    await page.locator('.offcanvas-icon').click({ force: true });
    await page.waitForTimeout(900);
    const opened = await page.evaluate(() => {
      const e = document.querySelector('.offcanvas-main');
      const r = e.getBoundingClientRect();
      return { display: getComputedStyle(e).display, width: r.width, height: r.height, innerWidth: innerWidth };
    });
    await page.locator('.close-icon').click({ force: true });
    await page.waitForTimeout(900);
    const closed = await page.evaluate(() => {
      const e = document.querySelector('.offcanvas-main');
      const s = getComputedStyle(e);
      const r = e.getBoundingClientRect();
      return {
        display: s.display,
        transform: s.transform,
        right: r.right,
        hidden: s.display === 'none' || r.right <= 1,
      };
    });
    const ok = before.display === 'none' && opened.display !== 'none' && opened.width >= opened.innerWidth - 2 && closed.hidden
      && data.consoleErrors.length === 0 && data.externalRequests.length === 0;
    report.functional.mobileMenu = { ok, before, opened, closed, consoleErrors: data.consoleErrors, externalRequests: data.externalRequests };
    console.log(ok ? '[ OK ] menu mobile: apertura e chiusura' : `[FAIL] menu mobile: ${JSON.stringify(report.functional.mobileMenu)}`);
    if (!ok) failures.push({ page: 'functional mobile menu', issues: ['menu mobile'] });
    await ctx.close();
  }

  // 4) Pagina 404 personalizzata
  {
    const ctx = await browser.newContext(VIEWPORTS.desktop);
    const page = await ctx.newPage();
    const data = attachCollectors(page, { expectStatus: 404 });
    await page.goto(`${BASE}/pagina-inesistente-verifica`, { waitUntil: 'load' });
    await page.waitForTimeout(500);
    const info = await page.evaluate(() => ({ title: document.title, h1: [...document.querySelectorAll('h1')].map((e) => e.innerText.trim()) }));
    // il browser registra un console error fisiologico per il documento 404
    const unexpectedConsoleErrors = data.consoleErrors.filter((t) => !/status of 404/.test(t));
    const ok = data.documentStatus === 404 && unexpectedConsoleErrors.length === 0 && data.externalRequests.length === 0
      && data.badResponses.every((r) => r.startsWith('404 ')) && Boolean(info.title);
    report.functional.notFound = { ok, status: data.documentStatus, ...info, consoleErrors: data.consoleErrors, badResponses: data.badResponses };
    console.log(ok ? `[ OK ] 404 personalizzata (status ${data.documentStatus}, "${info.title}")` : `[FAIL] 404: ${JSON.stringify(report.functional.notFound)}`);
    if (!ok) failures.push({ page: 'functional 404', issues: ['pagina 404'] });
    await ctx.close();
  }

  await browser.close();
  report.failures = failures;
  report.ok = failures.length === 0;
  fs.writeFileSync(REPORT_PATH, JSON.stringify(report, null, 2));
  console.log(report.ok ? '\nTUTTE LE VERIFICHE BROWSER SONO PASSATE' : `\nVERIFICHE FALLITE: ${failures.length}`);
  if (failures.length) {
    console.log(JSON.stringify(failures, null, 2));
    process.exit(1);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
