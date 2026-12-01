# -*- coding: utf-8 -*-
"""规章批处理 v2：CFR/最终规则/AC → 条款库 + 2.1 索引 + 2.2 引用 + 2.3 术语 + 2.4 数值"""
import os, re, json

SRC_DIR = r'E:\自动化\低空\验证\规章'
OUT_DIR = r'E:\自动化\低空\验证\规则挖掘材料包\步骤二-证据检索'
LIB_DIR = os.path.join(OUT_DIR, '条款库')
os.makedirs(LIB_DIR, exist_ok=True)

FILES = [
    ('14 CFR Part 107 (up to date as of 5-18-2026)_translation_Chinese.md', 'CFR-107.md', '14 CFR 107', 'eCFR（至2026-05-18）', '小型无人航空器系统（民用）', '法条'),
    ('14 CFR Part 89 (up to date as of 5-18-2026)_translation_Chinese.md', 'CFR-89.md', '14 CFR 89', 'eCFR（至2026-05-18）', '远程识别（无人航空器）', '法条'),
    ('14 CFR Part 71 (up to date as of 5-18-2026)_translation_Chinese.md', 'CFR-71.md', '14 CFR 71', 'eCFR（至2026-05-18）', '空域分类与划设（A~G类、特殊使用空域）', '法条'),
    ('14 CFR Part 137 (up to date as of 5-18-2026)_translation_Chinese.md', 'CFR-137.md', '14 CFR 137', 'eCFR（至2026-05-18）', '农业航空器运行', '法条'),
    ('14 CFR Part 194 (up to date as of 5-18-2026)_translation_Chinese.md', 'CFR-194.md', '14 CFR 194', 'eCFR（至2026-05-18；另有 PDF 版 SFAR No.120，2026-01-01，作参考）', '动力升降飞行器（SFAR No.120）：驾驶员执照与训练、运行要求', '法条'),
    ('14 CFR Part 194 补遗（自PDF）.md', 'CFR-194补遗.md', '14 CFR 194 补遗', 'SFAR No.120 PDF（2026-01-01）补遗：§194.313', '动力升降飞行器（SFAR No.120）：飞行记录器规范（机翼升力模式）', '法条'),
    ('14 CFR Part 91 补遗（自官方PDF翻译）.md', 'CFR-91补遗.md', '14 CFR 91 补遗', '官方 PDF CFR-2026（2026-01-01）翻译补遗：14 条', '一般运行与飞行规则（被引用条款补全）', '法条'),
    ('14 CFR Part 135 补遗（自官方PDF翻译）.md', 'CFR-135补遗.md', '14 CFR 135 补遗', '官方 PDF CFR-2026（2026-01-01）翻译补遗：11 条', '按需运行与短程运输（被引用条款补全）', '法条'),
    ('14 CFR Part 48 补遗（自官方PDF翻译）.md', 'CFR-48补遗.md', '14 CFR 48 补遗', '官方 PDF CFR-2025 翻译补遗：2 条', '小型无人驾驶航空器注册', '法条'),
    ('146及108_中文版.md', 'FR-146-108.md', '最终规则（146及108）', '最终规则文本（PDF转文本）', 'Part 146（航空服务供应方，名称待核）＋Part 108 超视距运行；含对多部的修订条款', '最终规则'),
    ('AC_107-2A_translation_Chinese.md', 'AC-107-2A.md', 'AC 107-2A', 'AC 107-2A', '小型UAS运行（指导材料）', '咨询通告'),
    ('AC_61-146_translation_Chinese.md', 'AC-61-146.md', 'AC 61-146', 'AC 61-146', '远程飞行员培训（指导材料）', '咨询通告'),
]

SEC_HEAD = re.compile(r'^(#{1,4})\s*§\s*(\d{1,3})\.(\d{1,4})[.。]?\s*(.*)$')
DIAN_SEC = re.compile(r'^#{1,4}\s*第(\d{1,3})\.(\d{1,4})[条节][：:]?\s*(.+)$')                          # "第107.49节/第107.57条(：) 标题"样式
BOLD_SEC = re.compile(r'^-?\s*\*{1,3}\s*§\s*(\d{1,3})\.(\d{1,4})[.。]?\s*(.+?)\*{1,3}\s*$')      # 加粗列表行条款标题
PLAIN_SEC = re.compile(r'^§\s*(\d{1,3})\.(\d{1,4})\s*[.。]?\s+([^。]{2,50})[.。]?\s*$')           # 行首无标记（纯标题行）
PLAIN_SEC2 = re.compile(r'^§\s*(\d{1,3})\.(\d{1,4})\s+([^。]{2,50})[。.]\s*(.{10,})$')          # 标题句+正文同行（PDF断行）
AC_HEAD = re.compile(r'^#\s+(\d{1,2}(?:\.\d{1,3}){1,3})[.。]?\s*(.*)$')   # 一级标题编节号
ACB = re.compile(r'^\*\*(\d{1,2}(?:\.\d{1,3}){1,5})(?![.\d])[.。]?\s*(.*?)\*\*')  # 加粗段号（至5层）
AC_CH = re.compile(r'^#\s+(第?\s*\d+\s*章.*|附录.*)$')
XREF = re.compile(r'§\s*(\d{1,3})\.(\d{1,4})')
NUM = re.compile(r'(\d+(?:\.\d+)?)\s*(米|千米|公里|公斤|千克|克|吨|磅|英尺|海里|英里|节|秒|分钟|小时|天|日|月|年|度|米每秒|摄氏度|Hz|赫兹|m|km|ft|kg|lb|gal|min|h|%|℃)\b')
QUAL = re.compile(r'(不低于|不超过|不得超过|不少于|至多|至少|最多|最少|小于|大于|超过|低于|高于|≤|≥|<|>)')
DEF_BOLD = re.compile(r'^-?\s*\*\*(.+?)\*\*\s*[：:]?\s*(是指|指|意味着|指的是)')
DEF_PLAIN = re.compile(r'^([^，。：:（()·\s]{2,24})\s*[（(]\s*([A-Za-z][^（）()]{1,60})\s*[）)]\s*(是指|指|意味着|指的是)')
DEF_PLAIN2 = re.compile(r'^([^，。：:（()·\s]{2,20})\s*(是指|指)')

clauses = []
cl_no = 0
for fname, libname, short, ver, applic, ctype in FILES:
    text = open(os.path.join(SRC_DIR, fname), encoding='utf-8').read()
    lines = text.split('\n')
    units, cur, amend, ch = [], None, '', ''
    for ln in lines:
        if ctype in ('法条', '最终规则'):
            mt = None
            pending = None
            h = SEC_HEAD.match(ln)
            if h:
                mt = (h.group(2), h.group(3), h.group(4))
            else:
                dn = DIAN_SEC.match(ln)
                if dn:
                    mt = (dn.group(1), dn.group(2), dn.group(3))
                else:
                    b = BOLD_SEC.match(ln)
                    if b:
                        mt = (b.group(1), b.group(2), b.group(3))
                    else:
                        ln2 = re.sub(r'[\s*·]+$', '', ln.rstrip())  # 剥离尾部省略标记 * * * * *
                        p = PLAIN_SEC.match(ln2)
                        p2 = PLAIN_SEC2.match(ln2)
                        if p and not re.match(r'^(表|附|见|参见|根据|除|本)', p.group(3)):
                            mt = (p.group(1), p.group(2), p.group(3))
                        elif p2 and not re.match(r'^(表|附|见|参见|根据|除|本)', p2.group(3)):
                            mt = (p2.group(1), p2.group(2), p2.group(3))
                            pending = p2.group(4).strip()
            if mt:
                if cur: units.append(cur)
                cur = [f'{mt[0]}.{mt[1]}', str(mt[2]).strip(), [], amend]
                amend = ''
                if pending:
                    cur[2].append(pending)
                continue
            am = re.search(r'■\s*\d+\.', ln)
            if am:
                amend = ln[am.start():].strip()[:60]
                ln = ln[:am.start()].rstrip()
                if not ln: continue
            if cur: cur[2].append(ln)
        else:
            mc = AC_CH.match(ln)
            if mc: ch = mc.group(1).strip()[:30]; continue
            m = AC_HEAD.match(ln)
            mb = ACB.match(ln)
            if m:
                if cur: units.append(cur)
                cur = [f'{short} {m.group(1)}', (ch + ' / ' if ch else '') + m.group(2).strip(), [], '']
            elif mb:
                if cur: units.append(cur)
                title = mb.group(2).strip()
                title = re.split(r'[。.，]', title)[0][:40] if title else '（无题）'
                rest = ln[mb.end():].strip()
                cur = [f'{short} {mb.group(1)}', (ch + ' / ' if ch else '') + title, [rest] if rest else [], '']
            elif cur: cur[2].append(ln)
    if cur: units.append(cur)
    out = [f'# 条款库｜{short}（{ver}）', '',
           f'- 适用对象（部级）：{applic}', f'- 类型：{ctype}（{"强制条款" if ctype != "咨询通告" else "指导材料，支持等级按 C 类比参考"}）',
           '- 切分：条款语义完整（按 § 条号 / AC 节号）；入库核对：**待人工核**', '']
    n0 = cl_no
    for ref, title, body, ctx in units:
        bodytxt = '\n'.join(body).strip()
        if len(bodytxt) < 15: continue
        cl_no += 1
        cid = f'CL-{cl_no:04d}'
        clauses.append(dict(id=cid, src=short, ver=ver, ref=ref, title=title,
                            text=bodytxt, type=ctype, ctx=ctx, applic=applic))
        out.append(f'---\n## {cid}｜§ {ref}　{title}')
        if ctx: out.append(f'- 修正案上下文：{ctx}')
        out.append(f'- 适用对象：{applic}（分条适用性以正文为准，待核）')
        out.append(''); out.append(bodytxt); out.append('')
    open(os.path.join(LIB_DIR, libname), 'w', encoding='utf-8').write('\n'.join(out))
    print(f'{short}: {cl_no - n0} 条款 -> {libname}')

# ---- 2.2 交叉引用 ----
ref_index = {c['ref']: c['id'] for c in clauses if c['type'] != '咨询通告'}
edges, seen = [], set()
for c in clauses:
    for m in XREF.finditer(c['text']):
        tgt = f'{m.group(1)}.{m.group(2)}'
        if tgt == c['ref']: continue
        k = (c['id'], tgt)
        if k in seen: continue
        seen.add(k)
        tgtid = ref_index.get(tgt, '')
        tgttitle = next((cc['title'] for cc in clauses if cc['ref'] == tgt), '')
        rtype = '定义引用' if '定义' in tgttitle else '参见（待核）'
        seg = c['text'][max(0, m.start() - 12):m.end() + 14].replace('\n', ' ')
        edges.append((c['id'], c['src'], c['ref'], tgt, tgtid, rtype, seg))

# ---- 2.4 数值 ----
values, vseen = [], set()
for c in clauses:
    for m in NUM.finditer(c['text']):
        num, unit = m.group(1), m.group(2)
        if re.match(r'^\d{1,3}\.\d{1,4}$', num): continue
        if m.start() > 0 and c['text'][m.start() - 1] in '年月':  # 日期误捕过滤
            continue
        pre = c['text'][max(0, m.start() - 18):m.start()]
        q = QUAL.search(pre)
        seg = (q.group(0) + ' ' if q else '') + num + unit
        k = (c['id'], seg)
        if k in vseen: continue
        vseen.add(k)
        ctx = c['text'][max(0, m.start() - 25):m.end() + 15].replace('\n', ' ')
        values.append((c['id'], c['src'], c['ref'], seg, ctx))

# ---- 2.3 术语 ----
terms = []
for c in clauses:
    if '定义' in c['title'] and c['type'] != '咨询通告':
        for ln in c['text'].split('\n'):
            ln = ln.strip()
            m = DEF_BOLD.match(ln)
            if m:
                term = m.group(1).strip()
                en = ''
                pm = re.search(r'[（(]([^（）()]{2,60})[)）]', term)
                if pm: en = pm.group(1).strip(); term = (term[:pm.start()] + term[pm.end():]).strip()
                defin = ln[m.end():].lstrip('，。：: ').strip()[:150]
                terms.append((term, en, defin, f'{c["src"]} § {c["ref"]}'))
                continue
            mp = DEF_PLAIN.match(ln)
            if mp:
                terms.append((mp.group(1).strip(), mp.group(2).strip(), ln[mp.end():].lstrip('，。：: ').strip()[:150], f'{c["src"]} § {c["ref"]}'))
                continue
            mp2 = DEF_PLAIN2.match(ln)
            if mp2 and len(ln) > 8:
                terms.append((mp2.group(1).strip(), '', ln[mp2.end():].lstrip('，。：: ').strip()[:150], f'{c["src"]} § {c["ref"]}'))

# ---- 版本重复核对（FR-108 修订条 vs eCFR 同条号）----
fr = {c['ref'] for c in clauses if c['src'] == '最终规则（146及108）'}
dups = []
for c in clauses:
    if c['src'] != '最终规则（146及108）' and c['ref'] in fr:
        dups.append(c['ref'])

json.dump(dict(clauses=[{**c, 'text': c['text'][:160] + '…'} for c in clauses],
               edges=edges, values=values, terms=terms, dups=sorted(set(dups))),
          open(os.path.join(OUT_DIR, '_extract_result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'\n总计：条款 {len(clauses)}｜引用边 {len(edges)}｜数值 {len(values)}｜术语 {len(terms)}｜FR与eCFR同条号重复 {len(set(dups))}')

# ---- 逐条模板字段抽取 ----
DATE = re.compile(r'(\d{4})年(\d{1,2})月(\d{1,2})日')
REGION_KW = ['B 类', 'C 类', 'D 类', 'E 类', 'G 类', '管制空域', '机场', '人群上空', '夜间', '视距内', '超视距', '禁飞', '特殊使用空域', '限制区', '警戒区', '农田', '人口稠密']
TERM_KW = ['间隔', '速度', '高度', '重量', '远程识别', '链路', '失联', '探测', '避让', '空域', '机场', '人群', '夜间', '能见度', '云', '观察员', '豁免', '批准', '许可', '证书', '培训', '记录', '报告', '检查', '维护', '性能', '航路', '运行意图', '协调', '着陆', '起飞', '应急', '悬停', '下降', '返航', '加减速']

def clause_date(c):
    tail = c['text'][-260:]
    ds = DATE.findall(tail)
    if ds:
        y, m, d = ds[-1]
        return f'{y}-{int(m):02d}-{int(d):02d}（条款修订日）'
    if c['src'] == '最终规则（BVLOS）':
        return '最终规则文本（含 ■ 修正案指令）'
    return c['ver']

def clause_region(c):
    t = c['text'][:400]
    hits = []
    for k in REGION_KW:
        if k.replace(' ', '') in t.replace(' ', ''):
            hits.append(k)
    if hits:
        return '、'.join(hits[:4]) + '（正文检出）'
    return '部级适用范围（见各部适用条款）'

def clause_kw(c):
    t = (c['title'] + ' ' + c['text'])[:500]
    hits = []
    for k in TERM_KW:
        if k in t and k not in hits:
            hits.append(k)
    return '/'.join(hits[:6]) if hits else '（待补）'

vals_by_cl, refs_by_cl = {}, {}
for v in values:
    vals_by_cl.setdefault(v[0], []).append(v[3])
for e in edges:
    refs_by_cl.setdefault(e[0], []).append('§ ' + e[3])

def cell(vals, cap=6):
    u = []
    for x in vals:
        if x not in u: u.append(x)
    s = '、'.join(u[:cap])
    return s + (' 等' if len(u) > cap else '') if u else '—'

# ================= 生成四张表 =================
by_src = {}
for c in clauses:
    by_src.setdefault(c['src'], []).append(c)

# --- 2.1 ---
L = ['# 2.1 条款库与条款级索引（真实数据版）', '',
     '## 材料用途',
     '证据检索的数据源：10 份规章文件（5 部 14 CFR + BVLOS 最终规则文本 + 4 份咨询通告）已按条款级切分入库。**条款全文存于子文件夹《条款库/》**（按来源分文件），本文件是索引与统计。切分原则：条款语义完整，要求与例外不分离（§ 条号制天然满足）。', '',
     '## 源文件与适用对象（部级）', '',
     '| 来源 | 版本 | 适用对象（部级） | 类型 | 条款数 | 库文件 |',
     '|---|---|---|---|---|---|']
for short, _, ver, applic, ctype in [(f[2], 0, f[3], f[4], f[5]) for f in FILES]:
    n = len(by_src.get(short, []))
    lib = next(f[1] for f in FILES if f[2] == short)
    L.append(f'| {short} | {ver} | {applic} | {ctype} | {n} | 条款库/{lib} |')
L += ['', '> 注：①最终规则文本含**新设 Part 146**（§146.1 起，航空服务供应方类新部——名称待核）及对 §36/43/45/48/61/89/91/107/119/133/135/137 等部的修订条款（与 eCFR 同条号并存者见版本核对清单）；②原 AC 194-1/194-2 已由项目方移除，如需动力升降指导材料另行提供；③ Part 194 另有 PDF 版《SFAR No.120》（2026-01-01 版）作参考来源。']
L += ['', '## 条款级索引（全部 ' + str(len(clauses)) + ' 条，按模板全字段）', '',
      '> 字段口径：**版本/生效日期**＝条款尾部[文件来源]注记的最新修订日期（机读，无注记时退回源级版本）；**适用对象**＝部级预填（分条适用性以正文为准，待核）；**适用区域**＝正文关键词检出（无检出＝部级）；**条款原文**＝节选前 120 字，全文见《条款库/》对应 CL 条目；**关键词/数值项/关联引用**＝机读抽取。', '',
      '| 条款ID | 文件名/条号 | 版本/生效日期 | 适用对象 | 适用区域 | 条款原文（节选） | 关键词 | 数值项 | 关联引用 | 入库核对 |',
      '|---|---|---|---|---|---|---|---|---|---|']
for c in clauses:
    excerpt = re.sub(r'\s+', ' ', c['text'])[:120]
    L.append(f"| {c['id']} | {c['src']} § {c['ref']} | {clause_date(c)} | {c['applic']} | {clause_region(c)} | {excerpt}… | {clause_kw(c)} | {cell(vals_by_cl.get(c['id'], []))} | {cell(refs_by_cl.get(c['id'], []), 5)} | 待核 |")
L += ['', '## ⚠ 版本核对清单（FR-108 修订条 与 eCFR 同条号并存，' + str(len(set(dups))) + ' 条）', '',
      '最终规则文本中被修订的 §107/§89 等条款与 eCFR 版同条号并存。**以最新生效文本为准（最终规则颁布后 eCFR 应已并入，需人工核对两版差异后择一为准，另一版标记"历史版本"）**：', '']
for d in sorted(set(dups)):
    L.append(f'- § {d}')
L += ['', '## 入库待办', '',
      '1. 全部条款"入库核对=待核"：需人工抽核切分完整性（有无断条/并条）与标题-正文对应；',
      '2. 上表"数值项/引用"为机读计数，具体见 2.4/2.2；',
      '3. AC 类为指导材料：检索命中后按 C 级（类比参考）使用，不得作为要求引用；',
      '4. 适用对象为部级预填，分条适用性以条款正文 (a) 款为准，逐步细化。', '',
      '## 检索覆盖记录（运行时填写）', '',
      '| 轮次 | 已查主题 | 结果 | 结论 |', '|---|---|---|---|',
      '| （待运行） | | | |']
open(os.path.join(OUT_DIR, '2.1-条款库与条款级索引.md'), 'w', encoding='utf-8').write('\n'.join(L))
print('2.1 written')

# --- 2.2 ---
L = ['# 2.2 条款交叉引用关系表（真实数据版）', '',
     '## 材料用途',
     '由条款正文中的 § 引用机读抽取（' + str(len(edges)) + ' 条边，同条款同目标去重）。引用类型自动判定：目标条标题含"定义"→定义引用；其余→参见（待核）——例外挂靠/上位条款两类需人工复核后改标。', '',
     '| 引用方ID | 引用方来源 | 引用方条号 | 指向条号 | 指向ID（未命中=空） | 类型 | 上下文片段 |', '|---|---|---|---|---|---|---|']
for e in edges:
    L.append(f'| {e[0]} | {e[1]} | {e[2]} | {e[3]} | {e[4]} | {e[5]} | {e[6][:40]} |')
L += ['', '## 使用规则', '',
      '1. 检索命中任一条款 → 按本表回读全部指向条款；指向ID 为空 = 目标条款不在库内，见下方"悬空引用清单"；',
      '2. 定义引用优先回读（适用比对前必读）；',
      '3. 类型"参见（待核）"中预计含例外挂靠与上位条款，人工复核后改标；',
      '4. 本表为机读初稿，双向关系（被引用）可由 引用方/指向 两列反查。', '',
      '## 悬空引用清单（目标条款不在库内）', '']
in_parts = {'107', '89', '71', '137', '194', '108', '146'}
dang = [e for e in edges if not e[4]]
tgt_src, tgt_cnt = {}, {}
for e in dang:
    tgt_cnt[e[3]] = tgt_cnt.get(e[3], 0) + 1
    tgt_src.setdefault(e[3], set()).add(e[1])
miss_in = {t: c for t, c in tgt_cnt.items() if t.split('.')[0] in in_parts}
miss_out = {t: c for t, c in tgt_cnt.items() if t.split('.')[0] not in in_parts}
L.append(f'悬空引用共 **{len(dang)}** 条边、{len(tgt_cnt)} 个目标，分两类：')
L += ['', f'### 一、库内部条款缺失（{len(miss_in)} 个目标——源文件格式/目录项问题，需人工补录）', '',
      '| 目标条号 | 被引次数 | 引用来源 | 处置 |', '|---|---|---|---|']
for t, c in sorted(miss_in.items(), key=lambda x: -x[1]):
    L.append(f'| § {t} | {c} | {"、".join(sorted(tgt_src[t]))} | 人工核查源文件（目录项无正文/特殊格式），补录后消除 |')
out_pc = {}
for t, c in miss_out.items():
    p = t.split('.')[0]
    out_pc[p] = out_pc.get(p, 0) + c
L += ['', f'### 二、库外部其他部（{len(miss_out)} 个目标、{sum(miss_out.values())} 条边——范围外，登记待补）', '',
      '| 目标部 | 引用次数 | 说明 |', '|---|---|---|']
note_map = {'91': '含 §91.113 避让规则（右行规则）——对间隔/优先研究高价值，建议纳入', 
            '61': '飞行员资质系列（§61.113/129 等）——人员资质类边界', 
            '135': '运行合格审定——运营人侧边界', 
            '21': '适航审定（§21.17/191 特许飞行/试验）', 
            '1': '§1.1 通用定义——定义引用应优先回读'}
for p, c in sorted(out_pc.items(), key=lambda x: -x[1]):
    L.append(f'| § {p} 部 | {c} | {note_map.get(p, "范围外，需要时补入")} |')
L += ['', '> 处置规则：库外目标在检索命中涉及条款时，登记"他部引用待补"，不阻塞当前研究；高价值部（§91/§61）建议下一批补入。']
open(os.path.join(OUT_DIR, '2.2-条款交叉引用关系表.md'), 'w', encoding='utf-8').write('\n'.join(L))
print('2.2 written')

# --- 2.3 ---
L = ['# 2.3 术语与同义词表（真实数据版）', '',
     '## 材料用法',
     '供查询改写与口语映射。本版术语从各部"定义"条款机读抽取（' + str(len(terms)) + ' 条）；法规未定义、但案例研究需要的设计概念保留在后半表。', '',
     '## 一、法规定义术语（机读抽取，格式待核）', '',
     '| 标准术语 | 英文 | 定义（截要） | 来源条款 |', '|---|---|---|---|']
for t in terms:
    L.append(f'| {t[0]} | {t[1]} | {t[2][:80]} | {t[3]} |')
L += ['', '## 二、研究设计概念（非法规定义，项目内通用）', '',
      '| 标准术语 | 同义词/口语 | 定义 | 性质 |', '|---|---|---|---|',
      '| 间隔 | 间距、距离 | 两航空器之间的空间间隔 | 法规定义＋口语 |',
      '| 调速 | 减速、变速 | 对速度的有意改变 | 设计概念 |',
      '| 前机/后机 | 领航机/跟随机 | 沿航向排序在先/在后的航空器 | 设计概念 |',
      '| 信息失效 | 数据失效、失联 | 状态数据龄期超限或链路中断（含 C2 失联） | 法规相关＋机型库预定行为 |',
      '| 恢复 | 解除、复原 | 从调整状态回到常规运行 | 设计概念 |',
      '| 持续确认 | 连续确认 | 条件不间断满足规定时长，中断重新计时 | 设计概念（待核） |',
      '| 触发条件 | 启动条件 | 引发规定动作的条件组合 | 设计概念 |', '',
      '## 三、口语映射登记（随对话增长）', '',
      '| 口语原文 | 标准术语 | 状态 |', '|---|---|---|',
      '| 普通航路轨道 | 报备自飞航路（美方规则体系下对应运行批准类别，待核） | 待核 |',
      '| 标高度 | 高度变更 | 已确认 |',
      '| 间隔"两级"↔"两机" | 易混口语音对 | 已澄清 |',
      '| 调 | 调速 | 待确认 |',
      '| 一前一后 | 前后（沿航向排序） | 待确认 |', '',
      '## 使用规则',
      '1. 查询改写按术语+同义双路检索；2. 定义冲突时按条款优先级（本部定义＞§1.1 通用定义）处理；3. 新映射经用户确认后入第三节。']
open(os.path.join(OUT_DIR, '2.3-术语与同义词表.md'), 'w', encoding='utf-8').write('\n'.join(L))
print('2.3 written')

# --- 2.4 ---
L = ['# 2.4 数值专项核对表（真实数据版）', '',
     '## 材料用途',
     '条款中出现的每个数值（含限定词）的核对清单，机读抽取 ' + str(len(values)) + ' 项。**等号语义与适用条件为机读初判（限定词取数值前最近一个），全部待人工核对**；未核对的数值，规则条文只能以参数名占位引用。', '',
     '| 数值ID | 数值（含限定词） | 条款 | 来源 | 上下文片段 | 核对要点 | 核对人 |', '|---|---|---|---|---|---|---|']
for i, v in enumerate(values, 1):
    L.append(f'| NV-{i:04d} | {v[3]} | {v[2]} | {v[1]} | {v[4][:46]} | 等号/单位/适用条件 | 待核 |')
L += ['', '## 常见错误（沿用）',
      '- 把"不少于"抄成"大于"（丢等号边界）；- 英制单位直接当公制用；- 数值脱离适用条件引用。', '',
      '## 统计',
      '- 单位分布与重点数值（如 55 磅、400 英尺、87 节、100 mph 等）将在人工核对后标注"已核"；',
      '- 与 1.2 机型库数值的联动核对（如远程识别 1 s 间隔 vs 条款要求）在步骤四 4.4 进行。']
open(os.path.join(OUT_DIR, '2.4-数值专项核对表.md'), 'w', encoding='utf-8').write('\n'.join(L))
print('2.4 written')
