/* Run against the built unified submission app with freshly seeded synthetic journals. */
import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { translations, locales } from '../src/research/translations.js';
import { productLabels } from '../src/research/productLabels.js';
import { amenityLabels } from '../src/map/amenityPresentation.js';

const { chromium } = await import(process.env.RENTWISE_PLAYWRIGHT_MODULE
  ? pathToFileURL(resolve(process.env.RENTWISE_PLAYWRIGHT_MODULE)).href : 'playwright');
const origin = new URL(process.env.RENTWISE_BROWSER_ORIGIN || 'http://127.0.0.1:18085');
assert.equal(origin.protocol, 'http:');
assert.equal(origin.hostname, '127.0.0.1');
const output = resolve(process.env.RENTWISE_BROWSER_OUTPUT || '/tmp/rentwise-browser-evidence');
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ headless: true, executablePath: process.env.RENTWISE_CHROMIUM_EXECUTABLE });
const matrix = [];
const prefix = '/api/research/synthetic';
const viewports = { desktop: [1440, 900], tablet: [768, 1024], mobile: [375, 812] };

async function check(name, run) {
  try { await run(); matrix.push({ name, status: 'PASS' }); }
  catch (error) { matrix.push({ name, status: 'FAIL', detail: error.message }); }
  console.log(JSON.stringify(matrix.at(-1)));
}

async function start(viewport) {
  const context = await browser.newContext({ viewport, reducedMotion: 'reduce', hasTouch: viewport.width <= 768 });
  await context.route('**/*', route => new URL(route.request().url()).origin === origin.origin
    ? route.continue() : route.abort());
  const page = await context.newPage();
  page.setDefaultTimeout(5500);
  await page.goto(origin.href);
  await page.locator('main h1').waitFor();
  return { context, page };
}

const text = async (locator, value) => {
  await locator.getByText(value, { exact: false }).first().waitFor({ state: 'visible' });
};

const coordinates = async (page, latitude = '40.18', longitude = '44.51') => {
  await page.locator('input[name=latitude]').fill(latitude);
  await page.locator('input[name=longitude]').fill(longitude);
  await page.locator('.map-coordinate-form button').click();
};

async function postUi(page, path, action, status = 200) {
  const [response] = await Promise.all([
    page.waitForResponse(response => new URL(response.url()).pathname === path && response.request().method() !== 'GET'),
    action(),
  ]);
  assert.equal(response.status(), status);
  return response.json();
}

async function verifyLayout(page) {
  const result = await page.evaluate(() => {
    const documentWidth = document.documentElement.clientWidth;
    const controls = [...document.querySelectorAll('button, input, select, textarea, nav a')]
      .filter(element => element.getClientRects().length && !element.closest('.leaflet-container'));
    const outside = controls.filter(element => {
      const box = element.getBoundingClientRect();
      return box.left < -1 || box.right > documentWidth + 1;
    }).map(element => element.id || element.textContent.trim().slice(0, 60));
    const clipped = controls.filter(element => element.tagName === 'BUTTON' &&
      (element.scrollWidth > element.clientWidth + 2 || element.scrollHeight > element.clientHeight + 2))
      .map(element => element.id || element.textContent.trim().slice(0, 60));
    const overlap = [];
    const boxes = controls.map(control => control.getBoundingClientRect());
    for (let left = 0; left < boxes.length; left++) {
      for (let right = left + 1; right < boxes.length; right++) {
        const a = boxes[left], b = boxes[right];
        const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (width > 2 && height > 2) overlap.push([controls[left], controls[right]]
          .map(element => element.id || element.textContent.trim().slice(0, 60)));
      }
    }
    return { viewport: documentWidth, scrollWidth: document.documentElement.scrollWidth, outside, clipped, overlap };
  });
  assert.ok(result.scrollWidth <= result.viewport + 1, JSON.stringify(result));
  assert.deepEqual(result.outside, [], JSON.stringify(result));
  assert.deepEqual(result.clipped, [], JSON.stringify(result));
  assert.deepEqual(result.overlap, [], JSON.stringify(result));
}

try {
  const { context, page } = await start({ width: 1440, height: 900 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const t = translations.en;
  await check('Homepage, navigation and visible keyboard focus', async () => {
    assert.equal(await page.locator('html').getAttribute('lang'), 'hy');
    await page.keyboard.press('Tab');
    const skip = page.locator('.integration-skip');
    assert.equal(await skip.evaluate(el => el === document.activeElement), true);
    assert.equal(await skip.evaluate(el => getComputedStyle(el).outlineStyle !== 'none'), true);
    await page.keyboard.press('Enter');
    assert.equal(new URL(page.url()).hash, '#main-content');
    assert.equal(await page.locator('main').evaluate(el => el === document.activeElement), true);
    await page.getByRole('button', { name: 'English', exact: true }).click();
    const cards = page.locator('.workspace-grid a');
    assert.equal(await cards.count(), 3);
    for (const card of await cards.all()) {
      const target = await card.getAttribute('href');
      await card.click();
      await page.locator(target + ':focus').waitFor();
      assert.equal(new URL(page.url()).hash, target);
      assert.equal(await page.locator('.integration-nav a[aria-current="page"]').getAttribute('href'), target);
      assert.equal(await page.locator('.hero').isVisible(), false);
      await page.goBack();
      await page.locator('.hero').waitFor();
      await page.goForward();
      await page.locator(target + ':focus').waitFor();
      await page.locator('.integration-nav a[href="#main-content"]').click();
      await page.locator('.hero').waitFor();
    }
    await page.goto(new URL('#research-analysis', origin).href);
    await page.locator('#sr-estimate-title').waitFor();
    await page.goto(new URL('#iv-title', origin).href);
    await page.locator('#iv-title:focus').waitFor();
    assert.equal(await page.locator('.integration-nav a[aria-current="page"]').count(), 0);
    await page.locator('.integration-skip').focus();
    await page.keyboard.press('Enter');
    await page.locator('#main-content:focus').waitFor();
    assert.equal(new URL(page.url()).hash, '#iv-title');

  });
  const view = async id => {
    const hash = '#' + id;
    if (new URL(page.url()).hash !== hash) {
      const link = page.locator(`.integration-nav a[href="${hash}"], .feature-subnav a[href="${hash}"]`);
      if (await link.count()) await link.first().click();
      else await page.evaluate(hash => { window.location.hash = hash; }, hash);
    }
    await page.locator(hash).waitFor();
  };
  const estimator = page.locator('form[aria-labelledby=sr-estimate-title]');
  await check('Estimator invalid input, loading and inference', async () => {
    await view('sr-estimate-title');
    await page.locator('#sr-area_sqm').fill('0');
    await estimator.locator('button').click();
    await estimator.getByRole('alert').waitFor();
    assert.equal(await page.locator('#sr-area_sqm').getAttribute('aria-invalid'), 'true');
    assert.equal(await page.locator('#sr-area_sqm').evaluate(el => el === document.activeElement), true);
    await page.locator('#sr-area_sqm').fill('65');
    const pattern = '**' + prefix + '/estimate';
    await page.route(pattern, async route => {
      const response = await route.fetch();
      await new Promise(done => setTimeout(done, 350));
      await route.fulfill({ response });
    }, { times: 1 });
    const response = page.waitForResponse(response => new URL(response.url()).pathname === prefix + '/estimate');
    await estimator.locator('button').click();
    await page.locator('.sr-output [role=status]').waitFor();
    assert.equal((await response).status(), 200);
    await text(page.locator('.sr-output'), t.currency);
  });
  await check('Prediction interval comes from the real endpoint', async () => {
    const result = await postUi(page, prefix + '/estimate-interval', () => page.locator('.sr-output button').click());
    assert.ok(result.interval_lower_amd <= result.estimated_monthly_rent_amd);
    assert.ok(result.estimated_monthly_rent_amd <= result.interval_upper_amd);
    await text(page.locator('.sr-interval-range'), new Intl.NumberFormat('en-US', {maximumFractionDigits:2}).format(result.interval_lower_amd));
    await view('sr-stat-title');
    await page.goBack();
    await page.locator('.sr-interval-range').waitFor();
    assert.equal(await page.locator('#sr-area_sqm').inputValue(), '65');
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: `${output}/estimator.png` });
  });
  await check('District charts, price anomalies and risk examples', async () => {
    await view('sr-stat-title');
    await page.locator('#sr-stat-district').selectOption('Կենտրոն');
    const stats = page.locator('section[aria-labelledby=sr-stat-title]');
    await text(stats, '300,000');
    await text(stats, t.statsWarning);
    const chart = stats.locator('.sr-stat-chart');
    await chart.getByRole('button', { name: t.statsMedianRent, exact: true }).click();
    await text(chart, '300,000');
    assert.equal(await chart.locator('.sr-stat-baseline').count(), 0);
    await chart.getByRole('button', { name: t.statsStdRent, exact: true }).click();
    await text(chart, '100,000');
    await chart.getByRole('button', { name: t.statsIndex, exact: true }).click();
    assert.ok(await chart.locator('.sr-stat-baseline').count() > 0);
    const help = stats.locator('.sr-help summary');
    await help.focus();
    await page.keyboard.press('Enter');
    await text(help.locator('..'), 'Standard deviation describes');
    await view('sr-risk-title');
    const examples = page.locator('#sr-risk-example');
    await examples.waitFor();
    assert.ok(await examples.locator('option').count() > 1);
    const risks = page.locator('section[aria-labelledby=sr-risk-title]');
    await text(risks, t.riWarning);
    for (const label of [t.riHigh, t.riLow]) {
      assert.ok(label, 'Missing anomaly label');
      for (const value of await examples.locator('option').evaluateAll(options => options.map(option => option.value))) {
        await examples.selectOption(value);
        if (await risks.getByRole('heading', { name: label, exact: true }).isVisible()) break;
      }
      await risks.getByRole('heading', { name: label, exact: true }).waitFor();
    }
  });
  await check('Coordinate valuation runs against the synthetic fixture endpoint', async () => {
    await view('sr-ontology-title');
    await view('sr-cv-title');
    const section = page.locator('section[aria-labelledby=sr-cv-title]');
    await section.locator('#sr-cv-preset').selectOption('interior');
    const result = await postUi(page, prefix + '/coordinate-valuation',
      () => section.getByRole('button', { name: t.cvSubmit }).click());
    assert.equal(result.outcome, 'synthetic_research_estimate');
    await text(section.locator('.sr-cv-status'), t.cvResolved);
    await text(section.locator('.sr-cv-model .sr-price'), t.currency);
    await section.locator('#sr-cv-preset').selectOption('outside');
    const unsupported = await postUi(page, prefix + '/coordinate-valuation',
      () => section.getByRole('button', { name: t.cvSubmit }).click());
    assert.equal(unsupported.outcome, 'outside_coverage');
    await text(section.locator('.sr-cv-status'), t.cvOutside);
    assert.equal(await section.locator('.sr-cv-model .sr-price').count(), 0);
  });
  await check('Ontology explorer filters and relationship navigation', async () => {
    await view('sr-ontology-title');
    await page.locator('#sr-ontology-category').selectOption('apartment');
    const entity = page.locator('#sr-ontology-entity');
    await entity.locator('option[value="apartment:a"]').waitFor({ state: 'attached' });
    await entity.selectOption('apartment:a');
    const explorer = page.locator('section[aria-labelledby=sr-ontology-title]');
    await explorer.getByRole('button', { name: 'Invented center A', exact: true }).first().click();
    await explorer.getByRole('heading', { name: 'Invented center A', exact: true }).waitFor();
  });
  await check('Outlier queue filter, review PATCH and persisted note', async () => {
    await view('sr-risk-title');
    await view('rq-title');
    await page.locator('#rq-status').selectOption('pending');
    const section = page.locator('section[aria-labelledby=rq-title]');
    await section.locator('.sr-review-list button').first().click();
    await section.locator('#rq-note').fill('Browser acceptance synthetic review');
    const response = page.waitForResponse(r => r.request().method() === 'PATCH' && r.url().includes('/outlier-reviews/'));
    await section.locator('form button[type=submit]').click();
    assert.equal((await response).status(), 200);
    await page.locator('#rq-status').selectOption('under_review');
    await section.locator('.sr-review-list button').first().click();
    await section.getByText(t.rqHistory, { exact: true }).click();
    await text(section, 'Browser acceptance synthetic review');
    const evidence = section.locator('details').filter({ hasText: t.riScope });
    await evidence.locator('summary').click();
    for (const [lang, button] of [['hy', 'Հայերեն'], ['ru', 'Русский'], ['en', 'English']]) {
      await page.getByRole('button', { name: button, exact: true }).click();
      await text(section, translations[lang].riScope);
    }
    await page.locator('#rq-status').selectOption('reviewed');
    await text(section, t.rqEmpty);
  });
  await check('Inventory and weekly workflow filters and details', async () => {
    await view('wf-title');
    for (const [tag, status] of [['iv', 'active'], ['wf', 'succeeded']]) {
      await view(tag+'-title');
      const section = page.locator(`section[aria-labelledby=${tag}-title]`);
      await section.locator(`#${tag}-status`).selectOption(status);
      await section.locator('.sr-review-list button').first().click();
      await section.locator('.sr-review-list button[aria-pressed=true]').waitFor();
      await section.locator('.sr-review-grid details').filter({hasText: tag === 'iv' ? t.ivHistory : t.provenance}).locator('summary').click();
    }
  });
  await check('Leaflet click, zoom, labels, invalid coordinates and amenity keyboard navigation', async () => {
    await view('map-context');
    await text(page.locator('.map-tile-status'), 'Some map tiles could not load');
    const map = page.locator('.leaflet-container');
    const body = await postUi(page, '/api/location/analyze', () => map.click({ position: { x: 85, y: 95 } }));
    assert.equal(body.data_kind, 'static_reference');
    await page.locator('.location-analysis-card').waitFor();
    await page.locator('.leaflet-control-zoom-in').click();
    const form = page.locator('.map-coordinate-form');
    assert.equal(await form.getByRole('spinbutton', { name: 'Latitude' }).count(), 1);
    assert.equal(await form.getByRole('spinbutton', { name: 'Longitude' }).count(), 1);
    await coordinates(page, '91');
    assert.equal(await form.locator('[name=latitude]').evaluate(el => el.validity.rangeOverflow), true);
    await coordinates(page);
    await text(page.getByRole('tabpanel'), amenityLabels.en.unavailable);
    const tabs = page.getByRole('tablist');
    const first = tabs.getByRole('tab', { name: 'Schools', exact: true });
    await first.focus();
    async function key(key, label) {
      await page.keyboard.press(key);
      const tab = tabs.getByRole('tab', { name: label, exact: true });
      assert.equal(await tab.getAttribute('aria-selected'), 'true');
      assert.equal(await tab.evaluate(el => el === document.activeElement), true);
      assert.equal(await tab.evaluate(el => getComputedStyle(el).outlineStyle !== 'none'), true);
    }
    await key('ArrowRight', 'Kindergartens');
    await key('End', 'Universities');
    await key('ArrowRight', 'Schools');
    await key('ArrowDown', 'Kindergartens');
    await key('Home', 'Schools');
    assert.ok(!(await tabs.innerText()).includes('(0)'));
    assert.equal(await page.getByRole('tabpanel').getByRole('status').count(), 1);
  });
  await check('Unavailable 3D keeps 2D usable and links to the synthetic coordinate assessment', async () => {
    const mode = page.getByRole('button', {name:'3D', exact:true});
    assert.equal(await mode.isDisabled(), true);
    await text(page.locator('#map-mode-note'), 'no verified source');
    await coordinates(page);
    const location = page.locator('.location-details');
    await text(location, '40.180000');
    await page.locator('.map-valuation-link a').click();
    await page.locator('#sr-cv-title:focus').waitFor();
    await text(page.locator('section[aria-labelledby=sr-cv-title]'), t.cvWarning);
    await page.goBack();
    await text(location, '40.180000');
    assert.equal(await mode.isDisabled(), true);
  });
  await check('Amenity timeout and retry return to unavailable', async () => {
    await page.route('**/api/amenities/nearby', async route => {
      await new Promise(done => setTimeout(done, 5600));
      await route.abort().catch(() => {});
    }, { times: 1 });
    await coordinates(page, '40.19');
    const panel = page.getByRole('tabpanel');
    await text(panel, amenityLabels.en.loading);
    await panel.getByText(amenityLabels.en.error).waitFor({ timeout: 7000 });
    await panel.getByRole('button', { name: amenityLabels.en.retry }).click();
    await text(panel, amenityLabels.en.unavailable);
  });
  await check('HY, EN, RU translations, number/currency format and reload persistence', async () => {
    for (const [lang, button] of [['hy', 'Հայերեն'], ['en', 'English'], ['ru', 'Русский']]) {
      await page.getByRole('button', { name: button, exact: true }).click();
      assert.equal(await page.locator('html').getAttribute('lang'), lang);
      assert.equal(await page.getByRole('button', { name: button, exact: true }).getAttribute('aria-pressed'), 'true');
      await view('sr-stat-title');
      await page.locator('#sr-stat-district').selectOption('Կենտրոն');
      const formatted = await page.evaluate(locale => new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(300000), locales[lang]);
      const stats = page.locator('section[aria-labelledby=sr-stat-title]');
      await stats.locator('dd').filter({ hasText: formatted }).first().waitFor();
      assert.ok((await stats.locator('dd').allTextContents()).some(value => value.includes(formatted)
        && value.includes(translations[lang].currency)), `Missing localized amount ${formatted} for ${lang}`);
      await view('map-context');
      await text(page.getByRole('tabpanel'), amenityLabels[lang].unavailable);
      await page.reload();
      assert.equal(await page.locator('html').getAttribute('lang'), lang);
      await coordinates(page);
      await text(page.getByRole('tabpanel'), amenityLabels[lang].unavailable);
    }
  });
  await check('Reduced motion and measured homepage and map contrast', async () => {
    assert.equal(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches), true);
    assert.equal(await page.locator('html').evaluate(el => getComputedStyle(el).scrollBehavior), 'auto');
    assert.equal(await page.locator('.location-score-progress-fill').evaluate(el => getComputedStyle(el).transitionDuration), '0s');
    await page.locator('.integration-nav a[href="#main-content"]').click();
    await page.locator('.hero').waitFor();
    const ratios = await page.evaluate(() => {
      const selectors = ['.hero-description', '.hero-features', '.nav-label', '.lang-btn:not(.active)',
        '.bottom-note', '.footer', '.apartment-map-heading p', '.location-analysis-row', '.location-analysis-note', '.amenity-tab.active'];
      const luminance = color => color.match(/\d+/g).slice(0, 3).map(Number)
        .map(n => n / 255).map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4)
        .reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0);
      return Object.fromEntries(selectors.map(selector => {
        const el = document.querySelector(selector);
        const foreground = luminance(getComputedStyle(el).color);
        let ancestor = el;
        while (getComputedStyle(ancestor).backgroundColor === 'rgba(0, 0, 0, 0)') ancestor = ancestor.parentElement;
        const background = luminance(getComputedStyle(ancestor).backgroundColor);
        return [selector, (Math.max(foreground, background) + .05) / (Math.min(foreground, background) + .05)];
      }));
    });
    assert.ok(Object.values(ratios).every(ratio => ratio >= 4.5), JSON.stringify(ratios));
    console.log('Contrast ratios', ratios);
  });
  await check('RentWise Lab navigation and real synthetic evidence endpoints', async () => {
    await page.getByRole('button', {name:'English', exact:true}).click();
    await page.getByRole('link', {name:'RentWise Lab', exact:true}).first().click();
    await page.getByRole('heading', {name:'RentWise Lab', exact:true}).waitFor();
    assert.equal(new URL(page.url()).pathname, '/research-demo/');
    for (const kind of ['parsing', 'pipeline', 'schedule']) {
      const section = page.locator(`section[aria-labelledby=lab-${kind}]`);
      const responsePromise = page.waitForResponse(r => new URL(r.url()).pathname === prefix + '/lab/' + kind);
      await section.getByRole('button', {name:'Load evidence'}).click();
      const response = await responsePromise;
      assert.equal(response.status(), 200);
      const report = await response.json();
      if (kind === 'parsing') {
        assert.equal(report.quarantined, 1);
        await text(section, 'Quarantined');
      } else if (kind === 'pipeline') {
        await text(section, 'RMSE');
      } else {
        assert.equal(report.next_run, null);
        assert.ok(report.last_success);
        await text(section, 'Last successful run');
      }
    }
  });
  await check('No uncaught browser-page errors', async () => assert.deepEqual(errors, []));
  await context.close();

  for (const [name, [width, height]] of Object.entries(viewports)) {
    await check(`Responsive ${name} ${width}×${height}, all three locales`, async () => {
      const { context, page } = await start({ width, height });
      try {
        for (const [lang, button] of [['hy', 'Հայերեն'], ['ru', 'Русский'], ['en', 'English']]) {
          await page.getByRole('button', { name: button, exact: true }).click();
          await page.locator('.integration-nav a[href="#map-context"]').click();
          assert.equal(new URL(page.url()).hash, '#map-context');
          const map = page.locator('.leaflet-container');
          if (width <= 768) await map.tap({ position: { x: 90, y: 110 } });
          else await map.click({ position: { x: 90, y: 110 } });
          await coordinates(page);
          await text(page.getByRole('tabpanel'), amenityLabels[lang].unavailable);
          await text(page.locator('#map-mode-note'), productLabels[lang].map3dUnavailable);
          await verifyLayout(page);
          for (const id of ['sr-estimate-title', 'sr-stat-title']) {
            await page.locator(`.integration-nav a[href="#${id}"]`).click();
            await page.locator(`#${id}:focus`).waitFor();
            await verifyLayout(page);
          }
        }
        await page.locator('.integration-nav a[href="#map-context"]').click();
        await page.locator('#map-context').waitFor();
        await page.screenshot({ path: `${output}/${name}-map.png` });
        await page.locator('.integration-nav a[href="#main-content"]').click();
        await page.locator('.hero').waitFor();
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({ path: `${output}/${name}.png` });
      } finally { await context.close(); }
    });
  }
} finally {
  await browser.close();
  await writeFile(`${output}/matrix.json`, JSON.stringify({ browser: browser.version(), matrix }, null, 2) + '\n');
}
if (matrix.some(row => row.status === 'FAIL')) process.exitCode = 1;
