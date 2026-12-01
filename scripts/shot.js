// 浏览器端到端：多轮人审直到定稿
const { chromium } = require('playwright-core');

const URL = 'http://127.0.0.1:8770';
const SCENE = process.argv[2] ||
  '某型四旋翼无人机，最大起飞重量 4.5 公斤，在城区河道执行巡检任务，' +
  '飞行高度 100 米，白天运行，超视距飞行，航线穿越两处人口密集区。';
const MAX_ROUNDS = 6;

async function waitIdle(page, tag) {
  const t0 = Date.now();
  let last = -1;
  while (Date.now() - t0 < 300000) {
    const st = await page.evaluate(() => ({
      running: window.__bridge.running, done: window.__bridge.done,
      err: window.__bridge.error, tools: window.__bridge.tools,
      cards: document.querySelectorAll('.clar-card').length,
      open: document.querySelectorAll('.clar-card:not(.done)').length,
      docCards: document.querySelectorAll('.preview-content .card').length,
      items: document.querySelectorAll('.preview-content .item').length,
    }));
    if (st.tools !== last) { last = st.tools; console.log(`    [${tag}] 工具 ${st.tools} 次，卡 ${st.cards}（待答 ${st.open}），条目 ${st.items}`); }
    if (st.err) { console.log('    错误:', st.err); return st; }
    if (st.done && !st.running) return st;
    await page.waitForTimeout(1200);
  }
  return null;
}

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('console', m => { if (m.type() === 'error' && !m.text().includes('favicon')) errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));

  await page.goto(URL, { waitUntil: 'networkidle' });
  await page.waitForTimeout(400);
  console.log('初始消息数:', await page.evaluate(() => document.querySelectorAll('.msg').length));

  await page.selectOption('.role-select', 'operator');
  await page.fill('#chatInput', SCENE);
  await page.click('[data-act="mining-send"]');
  let st = await waitIdle(page, 'R1');
  await page.screenshot({ path: 'shots/r1.png' });

  for (let i = 2; i <= MAX_ROUNDS; i++) {
    const open = await page.locator('.clar-card:not(.done) [data-act="clar-submit"]').count();
    if (!open) { console.log(`  第 ${i} 轮：无待答卡片，结束`); break; }
    console.log(`  → 提交第 ${i - 1} 张卡（采纳推荐）`);
    await page.locator('.clar-card:not(.done) [data-act="clar-submit"]').first().click();
    st = await waitIdle(page, 'R' + i);
    await page.screenshot({ path: `shots/r${i}.png` });
    const fin = await page.evaluate(() => document.querySelector('#chatBody').innerText.includes('已定稿'));
    if (fin) { console.log('  已定稿'); break; }
  }

  const final = await page.evaluate(() => ({
    tools: window.__bridge.tools,
    cards: document.querySelectorAll('.clar-card').length,
    open: document.querySelectorAll('.clar-card:not(.done)').length,
    docCards: document.querySelectorAll('.preview-content .card').length,
    items: document.querySelectorAll('.preview-content .item').length,
    status: (document.querySelector('.session-item.active .s-ph') || {}).innerText || '',
    tail: document.querySelector('#chatBody').innerText.slice(-260),
  }));
  console.log('\n最终:', JSON.stringify({ tools: final.tools, cards: final.cards, open: final.open, docCards: final.docCards, items: final.items, status: final.status }));
  console.log('末尾:\n' + final.tail);
  console.log('\n控制台错误:', errors.length ? errors.join('\n') : '无');
  await page.screenshot({ path: 'shots/final.png' });
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
