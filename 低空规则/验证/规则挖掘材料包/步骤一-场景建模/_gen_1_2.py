# -*- coding: utf-8 -*-
"""从无人机能力清单_提交自动化所v2.xlsx 生成 1.2-机型能力清单.md（含可靠性标记）"""
import openpyxl

SRC = r'E:\自动化\低空\民航\低空部分\数字飞行规则\无人机能力清单_提交自动化所v2.xlsx'
OUT = r'E:\自动化\低空\验证\规则挖掘材料包\步骤一-场景建模\1.2-机型能力清单.md'

COLOR2TAG = {
    'FFC6EFCE': '厂',   # 厂商值（官方/实测）
    'FFFFEB9C': '估',   # 工程预估或推断值
    'FFD9D9D9': '模',   # 未建模
    'FFFFC7CE': '缺',   # 未公开
}
TAG_FMT = '[%s]'

wb = openpyxl.load_workbook(SRC)
ws = wb['无人机能力清单']

models = [ws.cell(row=6, column=c).value for c in range(3, 9)]

rows = []
cat = ''
for r in range(7, 48):
    a = ws.cell(row=r, column=1).value
    if a:
        cat = str(a).strip()
    item = ws.cell(row=r, column=2).value
    vals = []
    for c in range(3, 9):
        cell = ws.cell(row=r, column=c)
        v = '' if cell.value is None else str(cell.value).strip()
        fill = cell.fill
        color = str(fill.fgColor.rgb) if (fill.patternType and fill.fgColor and fill.fgColor.type == 'rgb') else ''
        tag = COLOR2TAG.get(color, '?')
        vals.append(v + TAG_FMT % tag)
    rows.append([cat, str(item).strip()] + vals)

lines = []
lines.append('# 1.2 机型能力清单（系统内置库·查表制）——真实数据版')
lines.append('')
lines.append('## 材料定位')
lines.append('系统内置的机型能力库。对话中用户只需说明机型（含俗称），模型查本表即得全部能力——能力数据永远来自本库或手册，**不由模型估计**。')
lines.append('本版数据来自项目提交的《无人机能力清单_提交自动化所v2.xlsx》：6 个机型、9 大类 41 项能力，**每个数值带四级可靠性标记**。')
lines.append('')
lines.append('```')
lines.append('用户对话提到机型（"一架方舟40和一架V2000CG"）   ← 用户唯一要说的')
lines.append('        ↓  模型按机型名/别名检索本表')
lines.append('能力数据填入场景卡对象清单（标 CAP 编号＋可靠性级）')
lines.append('        ↓')
lines.append('步骤四 4.4 能力约束视图由本表推导')
lines.append('```')
lines.append('')
lines.append('## 数据可靠性标记（本库核心特性）')
lines.append('')
lines.append('| 标记 | 级别 | 含义 | 在规则研究中的用法 |')
lines.append('|---|---|---|---|')
lines.append('| [厂] | 厂商值（官方/实测） | 厂商公开资料写死的数，最可信 | 按**资料事实**采用 |')
lines.append('| [估] | 工程预估或推断值 | 系统有数值但非厂商实测；含典型建议值占位 | 按**[假设]级**使用：可支撑机制研究，结论标注受限，关键数值待厂商确认 |')
lines.append('| [模] | 未建模 | 系统未做此功能（如 DAA 待接入） | 按**能力缺项**处理：规则设计不得依赖该能力，涉及则走异常/限制路径 |')
lines.append('| [缺] | 未公开 | 厂商未提供数据且系统未填值（非不做） | **待补项**：可向厂商索取；研究期间按未知处理，不得推断为不具备 |')
lines.append('')
lines.append('## 机型索引')
lines.append('')
lines.append('| 库条目号 | 机型 | 别名/俗称 | 布局类型（整理判定） | 入库核对 |')
lines.append('|---|---|---|---|---|')
lines.append('| CAP-001 | 方舟40 | 待补 | 复合翼（垂直起降＋固定翼巡航） | 已核（文件导入） |')
lines.append('| CAP-002 | V2000CG | 待补 | 垂起固定翼（悬停需短时垂直段） | 已核 |')
lines.append('| CAP-003 | EH216-S | 待补 | 多旋翼（载人） | 已核 |')
lines.append('| CAP-004 | HY100 | 待补 | 固定翼（滑跑起降） | 已核 |')
lines.append('| CAP-005 | TD550D | 待补 | 共轴双旋翼 | 已核 |')
lines.append('| CAP-006 | FlyCart30 | 待补 | 复合翼 | 已核 |')
lines.append('')
lines.append('## 能力清单总表（41 项 × 6 机型）')
lines.append('')
lines.append('| 能力大类 | 能力项 | ' + ' | '.join(models) + ' |')
lines.append('|---|---|' + '---|' * len(models))
for row in rows:
    lines.append('| ' + ' | '.join(row) + ' |')
lines.append('')
lines.append('## 对话接口规则')
lines.append('1. 用户报机型（含俗称）→ 按机型名/别名匹配列 → 引用 CAP-xxx 条目；')
lines.append('2. 机型不在库 → 登记缺项：请用户提供手册摘录，或指定近似机型＋[估]级引用（结论受限）；')
lines.append('3. 构型差异：本表未分构型（如 FlyCart30 双电/单电已在值内注明）；未注明的构型差异按[缺]处理；')
lines.append('4. **可靠性联动**（重要）：引用[估]值做边界/可行性校核时，结论自动降为[假设]级并随成果标注；[模]能力不得写入允许行为清单（3.4），规则触发条件不得依赖[模]能力；')
lines.append('5. 库修订 → 4.4 能力约束视图同步更新，引用旧值的校核结论标"待重检"（依赖图传播，5.4）。')
lines.append('')
lines.append('## 与对话测试案例（方舟40×V2000CG）的关键衔接')
lines.append('')
lines.append('| 库内条目 | 对案例的影响 |')
lines.append('|---|---|')
lines.append('| 失联后预定行为：方舟40 [估] C2 中断>3 s 悬停保持并下降（城市区）；V2000CG [估] >5 s（一般区） | 直接构成待解决目的③（信息中断处置）的**机型侧前提**：两机已有失联预定行为，规则研究的是多机运行下该行为与间隔保持的协同（如后机失联转入悬停下降时，前机是否需要配合避让） |')
lines.append('| V2000CG 悬停能力＝"短时需垂直段"[估] | 其失联"悬停保持"受悬停时长约束——**潜在矛盾点**，已列为步骤四待校核项 |')
lines.append('| 数据回传 1 Hz、Remote ID 1 s 间隔[估] | 场景卡信息条件（更新频率）前提；与"数据龄期>2 s 失效"类条款判据的相容性在 2.4 数值核对 |')
lines.append('| 低电量自动返航阈值 25%[估] | 触发/恢复机制研究中的能源约束参考 |')
lines.append('| 复盘 Q-1/Q-2（两机型能力缺项） | **已可自答**——两机型均在库，对话若重跑，该问题不再占用提问名额 |')
lines.append('')
lines.append('## 使用规则')
lines.append('- 场景卡、参数清单（4.3）、校核视图（4.4）引用能力时**只写 CAP 编号＋能力项名＋可靠性级**，不复制数值（单一事实源）；')
lines.append('- 数值单位保留原文（含 km/h、km/min 等注记），引用时按 1.7 单位规范统一换算并登记；')
lines.append('- 本表结构（9 大类）与源文件一致；后续机型增补按同结构扩展，新增列需补别名与入库核对。')
lines.append('')
lines.append('## 来源与版本')
lines.append('- 源文件：无人机能力清单_提交自动化所v2.xlsx（工作表"无人机能力清单"）；')
lines.append('- 可靠性标记由源文件单元格底色机读转换（绿→厂、黄→估、灰→模、红→缺），转换脚本随包保留；')
lines.append('- 版本：v2 真实数据版（替代原虚构演示条目 X-1/Y-2）。')
lines.append('')

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('written:', OUT, '| rows:', len(rows))
