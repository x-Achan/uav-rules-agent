// UI 回归：右栏折叠 / 会话重命名 / 过程产物表格化 / 轨迹折叠 / 回车发送
const { chromium } = require('playwright-core');
const URL = 'http://127.0.0.1:8770';

const out = (k, v) => console.log(`  ${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`);

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));

  await page.goto(URL, { waitUntil: 'networkidle' });
  await page.waitForTimeout(500);

  const snap = async () => page.evaluate(() => {
    const pp = document.querySelector('.preview-panel');
    const rail = document.querySelector('.right-rail');
    const lay = document.querySelector('.mining-layout');
    return {
      layoutClass: lay ? lay.className : null,
      cols: lay ? getComputedStyle(lay).gridTemplateColumns : null,
      panelVisible: !!(pp && pp.offsetParent !== null),
      railVisible: !!(rail && rail.offsetParent !== null),
      railText: rail ? rail.innerText.replace(/\n/g, '|') : '',
    };
  });

  console.log('[1] 初始');
  out('state', await snap());

  console.log('[2] 点右栏顶部 › 收起');
  await page.click('.rp-collapse');
  await page.waitForTimeout(350);
  out('state', await snap());
  await page.screenshot({ path: 'shots/ui-2-collapsed.png' });

  console.log('[3] 点窄条展开');
  await page.click('.right-rail');
  await page.waitForTimeout(350);
  out('state', await snap());

  console.log('[4] 切「研究过程」再收起，验证窄条文案');
  await page.click('[data-act="right-tab"][data-tab="process"]');
  await page.waitForTimeout(200);
  await page.click('.rp-collapse');
  await page.waitForTimeout(300);
  out('state', await snap());
  await page.click('.right-rail');
  await page.waitForTimeout(300);

  console.log('[5] 左栏 ✎ 重命名');
  const item = page.locator('.session-item').first();
  await item.hover();
  await item.locator('.s-edit').click();
  out('输入框出现', await page.locator('.s-rename').count());
  await page.locator('.s-rename').fill('低空巡检场景A');
  await page.locator('.s-rename').press('Enter');
  await page.waitForTimeout(300);
  out('列表名 / 对话标题', await page.evaluate(() => [
    document.querySelector('.session-item .s-name').innerText,
    document.getElementById('chatTitle').innerText
  ]));

  console.log('[6] 双击标题重命名 + Esc 取消');
  await page.locator('.session-item .s-name').first().dblclick();
  await page.waitForTimeout(250);
  await page.locator('.s-rename').fill('不该保存的名字');
  await page.locator('.s-rename').press('Escape');
  await page.waitForTimeout(250);
  out('列表名（应不变）', await page.evaluate(() => document.querySelector('.session-item .s-name').innerText));

  console.log('[7] 回车发送 + 过程产物表格化（stub SSE，不调模型）');
  await page.evaluate(() => {
    const enc = new TextEncoder();
    const evs = [
      ['meta', { session_id: 'S-stub' }],
      ['tool_start', { name: 'upsert_scenario', label: '写入场景要素', args: { elements: [{ key: 'aircraft_class', value: '小型多旋翼' }] } }],
      ['tool_end', {
        name: 'upsert_scenario', label: '写入场景要素', ok: true,
        summary: '已写入 2 项要素：机型类别=小型多旋翼、运行方式=BVLOS。当前缺失 5 项。',
        ui: { type: 'scenario', payload: { filled: 2, total: 19, elements: [
          { label: '机型类别', value: '小型多旋翼', source: 'user', confirmed: true },
          { label: '视距条件', value: '超视距（BVLOS）', source: 'user', confirmed: false },
          { label: '高度上限(m)', value: null, source: null, confirmed: false },
        ] } }
      }],
      ['tool_start', { name: 'search_clauses', label: '检索条款', args: { query: '同航路 间隔' } }],
      ['tool_end', {
        name: 'search_clauses', label: '检索条款', ok: true,
        summary: '检索结果 2 条。等级说明：A 可直接支撑。',
        ui: { type: 'search', query: '同航路 间隔', hits: [
          { evidence_id: 'EV-01', clause_id: 'CAAC-26', article_no: '第二十六条', title: '运行间隔要求', level: 'A', score: 0.91 },
          { evidence_id: 'EV-02', clause_id: 'CAAC-31', article_no: '第三十一条', title: '航线报备', level: 'B', score: 0.74 },
        ] }
      }],
      ['tool_start', { name: 'draft_rule', label: '起草条目', args: { evidence_ids: ['EV-01'] } }],
      ['tool_end', {
        name: 'draft_rule', label: '起草条目', ok: false,
        summary: '被拦截：证据 EV-02 等级为 D，不得入库。',
        ui: { type: 'entries', payload: { entries: [
          { rid: 'R1', title: '同航路跟随·间隔保持', level: 'B', status: 'draft' },
        ] } }
      }],
      ['text', { text: '已记录场景要素并检索到 2 条条款，起草因证据等级不足被拦。' }],
      ['done', { payload: { stage: 'idle' }, doc: null }],
    ];
    window.fetch = async () => {
      let i = 0;
      return new Response(new ReadableStream({
        start(c) {
          const tick = () => {
            if (i >= evs.length) { c.close(); return; }
            const [e, d] = evs[i++];
            c.enqueue(enc.encode('event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n'));
            setTimeout(tick, i < 8 ? 240 : 1200);
          };
          tick();
        }
      }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
    };
  });
  await page.fill('#chatInput', '无人机在城区河道超视距巡检，高度100米');
  await page.locator('#chatInput').press('Enter');
  await page.waitForTimeout(1600);
  out('流未结束时', await page.evaluate(() => ({
    running: window.__bridge.running,
    sub: (document.querySelector('.rp-card.proc .sub') || {}).textContent || '',
    tables: [...document.querySelectorAll('.rp-process table.ptab')].map(t => t.innerText.replace(/\n/g, ' | ').slice(0, 90)),
    pre: document.querySelectorAll('.rp-process pre').length,
  })));
  await page.screenshot({ path: 'shots/ui-5-live-artifacts.png' });

  await page.waitForTimeout(4000);
  out('done 后', await page.evaluate(() => ({
    artifacts: (activeSession().artifacts || []).map(a => a.summary),
    traces: document.querySelectorAll('.trace').length,
    traceHead: (document.querySelector('.trace .trace-head') || {}).innerText || '',
    traceOpen: !!document.querySelector('.trace.open'),
    tables: document.querySelectorAll('.rp-process table.ptab').length,
    pre: document.querySelectorAll('.rp-process pre').length,
    jsonLeak: /evidence_id|"elements"|入参|EV-01.*\{/.test(document.querySelector('.rp-process').innerText),
    chatToolCards: document.querySelectorAll('#chatBody .msg-detail').length,
  })));
  await page.screenshot({ path: 'shots/ui-6-tables.png' });

  console.log('[8] 点箭头展开轨迹');
  await page.click('.trace .trace-head');
  await page.waitForTimeout(250);
  out('展开后', await page.evaluate(() => ({
    open: !!document.querySelector('.trace.open'),
    rows: [...document.querySelectorAll('.trace-row')].map(r => r.innerText.replace(/\n/g, ' ')),
  })));
  await page.screenshot({ path: 'shots/ui-7-trace-open.png' });

  console.log('[9] Shift+回车 换行不发送');
  const before = await page.evaluate(() => document.querySelectorAll('.msg.user').length);
  await page.fill('#chatInput', '第一行');
  await page.locator('#chatInput').press('Shift+Enter');
  await page.locator('#chatInput').type('第二行');
  await page.waitForTimeout(250);
  out('textarea 值', await page.evaluate(() => document.getElementById('chatInput').value));
  out('用户消息数', await page.evaluate(() => document.querySelectorAll('.msg.user').length) + ' (原 ' + before + ')');

  console.log('[10] 澄清卡片：推荐预选 + 一键采纳');
  await page.evaluate(() => {
    const enc = new TextEncoder();
    window.__calls = [];
    window.fetch = async (url, opt) => {
      window.__calls.push({ url, body: opt && opt.body ? JSON.parse(opt.body) : null });
      const first = window.__calls.length === 1;
      const evs = first ? [
        ['meta', { session_id: 'S-stub2' }],
        ['tool_start', { name: 'ask_human', label: '向您确认', args: {} }],
        ['tool_end', {
          name: 'ask_human', label: '向您确认', ok: true, summary: '提出 2 个待确认问题',
          ui: { type: 'clarify', card: {
            id: 'CARD-t1', title: '请确认两项运行条件', intro: '条款未给出具体阈值，需您裁决。',
            questions: [
              // 有推荐：应显示「推荐」徽标
              { qid: 'Q1', key: 'max_altitude_m', text: '运行高度取多少？',
                options: ['100 米', '120 米'], recommended: '100 米', recommended_auto: false,
                reason: '条款未给具体值，取保守值' },
              // 后端回退的推荐：带 recommended_auto，应显示「默认」而不是「推荐」
              { qid: 'Q2', key: 'operation_mode', text: '运行方式？',
                options: ['超视距（BVLOS）', '视距内（VLOS）'],
                recommended: '超视距（BVLOS）', recommended_auto: true },
            ] } }
        }],
        ['done', { payload: { stage: 'idle' }, doc: null }],
      ] : [
        ['meta', { session_id: 'S-stub2' }],
        ['text', { text: '已按推荐答复，继续处理。' }],
        ['done', { payload: { stage: 'idle' }, doc: null }],
      ];
      let i = 0;
      return new Response(new ReadableStream({
        start(c) {
          const tick = () => {
            if (i >= evs.length) { c.close(); return; }
            const [e, d] = evs[i++];
            c.enqueue(enc.encode('event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n'));
            setTimeout(tick, 60);
          };
          tick();
        }
      }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
    };
  });
  await page.fill('#chatInput', '继续');
  await page.locator('#chatInput').press('Enter');
  await page.waitForTimeout(1200);
  out('推荐预勾选', await page.evaluate(() => {
    const card = [...document.querySelectorAll('.clar-card')].pop();
    return {
      checked: [...card.querySelectorAll('.clar-opt input')].map(i => i.checked),
      chips: [...card.querySelectorAll('.o-rec')].map(e => e.textContent),
      recRows: card.querySelectorAll('.clar-opt.rec').length,
      buttons: [...card.querySelectorAll('.clar-actions button')].map(b => b.textContent.trim()),
    };
  }));
  await page.screenshot({ path: 'shots/ui-10-clarify-rec.png' });

  await page.evaluate(() => {
    const card = [...document.querySelectorAll('.clar-card')].pop();
    card.querySelector('[data-act="clar-accept"]').click();
  });
  await page.waitForTimeout(900);
  out('一键提交的 answers', await page.evaluate(() => {
    const c = window.__calls.find(x => String(x.url).includes('/api/answer'));
    return c ? c.body.answers : null;
  }));
  out('卡片已置为已提交', await page.evaluate(() => {
    const card = [...document.querySelectorAll('.clar-card')].pop();
    return { done: card.classList.contains('done'), tag: (card.querySelector('.clar-done-tag') || {}).textContent || '' };
  }));

  console.log('\n控制台错误:', errors.length ? errors.join('\n') : '无');
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
