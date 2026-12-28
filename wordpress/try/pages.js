// Open pages as an administrator. Print requests to other sites, script errors and PHP errors, and take pictures.
const { chromium } = require('playwright');
(async () => {
  const [out, ...paths] = process.argv.slice(2), site = 'http://127.0.0.1:9474';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 } });
  page.setDefaultTimeout(90000);
  let seen = new Set();
  page.on('request', r => { const u = new URL(r.url()); if (u.protocol.startsWith('http') && u.host !== '127.0.0.1:9474') seen.add(u.host); });
  page.on('pageerror', e => console.log('  script error:', e.message));
  for (const [i, path] of paths.entries()) {
    seen = new Set();
    const r = await page.goto(site + path, { waitUntil: 'load' });
    await page.waitForTimeout(1500);
    const html = await page.content();
    console.log(path, r.status(), 'other sites:', [...seen].join(', ') || 'none');
    for (const m of html.replace(/<[^>]+>/g, '').matchAll(/(Fatal error|Warning|Deprecated|Notice): .{0,200}/g)) console.log('  ' + m[0]);
    await page.screenshot({ path: `${out}/page-${i + 1}.png` });
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
