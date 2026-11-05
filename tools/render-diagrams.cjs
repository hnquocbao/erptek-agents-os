// Render docs/diagrams/*.mmd to SVG + PNG (2x) and fail any diagram that would not be readable.
// Usage: MERMAID_JS=/path/to/mermaid.min.js node tools/render-diagrams.cjs [maxWidthPx=1100]
// Needs Playwright with Chromium (pre-installed on the ERPTEK dev boxes) and mermaid@11 (npm i mermaid@11.4.1).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'docs', 'diagrams');
const OUT = path.join(SRC, 'rendered');
const MAX_W = Number(process.argv[2] || 1100);
const mermaidJs = process.env.MERMAID_JS || require.resolve('mermaid/dist/mermaid.min.js');

const classes = fs.readFileSync(path.join(SRC, '_classes.mmd'), 'utf8');
const files = fs.readdirSync(SRC).filter((f) => f.endsWith('.mmd') && !f.startsWith('_')).sort();

const config = {
  startOnLoad: false,
  theme: 'base',
  securityLevel: 'strict',
  themeVariables: {
    fontFamily: 'Helvetica, Arial, sans-serif',
    fontSize: '16px',
    primaryColor: '#eceeed',
    primaryBorderColor: '#5a5f5d',
    primaryTextColor: '#141414',
    lineColor: '#3d403e',
    clusterBkg: '#f7f8f7',
    clusterBorder: '#9aa09e',
    edgeLabelBackground: '#ffffff',
    actorBkg: '#cfe0f2',
    actorBorder: '#2f5c86',
    actorTextColor: '#141414',
    signalColor: '#3d403e',
    signalTextColor: '#141414',
    noteBkgColor: '#fff6cc',
    noteBorderColor: '#c9a200',
    labelBoxBkgColor: '#f6d3c4',
    labelBoxBorderColor: '#d9531c',
  },
  flowchart: { useMaxWidth: false, htmlLabels: true, nodeSpacing: 40, rankSpacing: 48, padding: 12 },
  sequence: { useMaxWidth: false, wrap: true, width: 150, actorMargin: 30, messageFontSize: 15, actorFontSize: 15, noteFontSize: 14 },
  state: { useMaxWidth: false },
};

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1400, height: 900 } });
  await page.setContent('<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff"><div id="host" style="display:inline-block;padding:24px;background:#fff"></div></body>');
  await page.addScriptTag({ path: mermaidJs });
  await page.evaluate((cfg) => mermaid.initialize(cfg), config);

  const report = [];
  let failed = 0;
  for (const f of files) {
    let src = fs.readFileSync(path.join(SRC, f), 'utf8');
    if (/^\s*flowchart/.test(src)) src += '\n' + classes;
    const id = 'd_' + f.replace(/[^a-z0-9]/gi, '_');
    const res = await page.evaluate(async ({ id, src }) => {
      const host = document.getElementById('host');
      host.innerHTML = '';
      const { svg } = await mermaid.render(id, src);
      host.innerHTML = svg;
      const el = host.querySelector('svg');
      const r = el.getBoundingClientRect();
      return { svg, w: Math.round(r.width), h: Math.round(r.height) };
    }, { id, src });
    const base = f.replace(/\.mmd$/, '');
    fs.writeFileSync(path.join(OUT, base + '.svg'), res.svg);
    const host = await page.$('#host');
    await host.screenshot({ path: path.join(OUT, base + '.png') });
    const ok = res.w <= MAX_W;
    if (!ok) failed++;
    report.push(`${ok ? 'OK  ' : 'WIDE'} ${base.padEnd(28)} ${String(res.w).padStart(5)} x ${res.h}`);
  }
  // HTML diagrams (e.g. the roadmap timeline): screenshot their #chart element.
  for (const f of fs.readdirSync(SRC).filter((f) => f.endsWith('.html')).sort()) {
    const hp = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1400, height: 900 } });
    await hp.goto('file://' + path.join(SRC, f));
    const el = await hp.$('#chart');
    const bb = await el.boundingBox();
    const base = f.replace(/\.html$/, '');
    await el.screenshot({ path: path.join(OUT, base + '.png') });
    const ok = bb.width <= MAX_W;
    if (!ok) failed++;
    report.push(`${ok ? 'OK  ' : 'WIDE'} ${base.padEnd(28)} ${String(Math.round(bb.width)).padStart(5)} x ${Math.round(bb.height)}`);
    await hp.close();
  }
  await browser.close();
  console.log(report.join('\n'));
  console.log(`${files.length} diagrams, ${failed} wider than ${MAX_W}px (text would shrink below 16px when fitted)`);
  process.exit(failed ? 1 : 0);
})();
