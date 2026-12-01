# ADR 0001 · 仓库按「前端 / 后端 / 文件库」三区重组

- 状态：已采纳
- 日期：2026-12-01

## 背景

原型是边聊边长的：入口脚本、后端包、单页前端、验证脚本全平铺在仓库根目录。
具体症状：

1. `app/` 与 `web/` 并列看不出谁是服务谁是页面，新人（含 AI 协作者）第一眼读不懂边界。
2. `web/index.html` 一个文件 7389 行，样式、逻辑、页面骨架混在一起，diff 无法 review。
3. 需求文档与验证材料（`低空规则/`）和代码同级，容易被误当作运行时输入。
4. 没有版本控制基线，任何重构都没有回滚点。

## 决策

采用**精简三区**，不引入 `apps/` + `packages/` 的多包 monorepo：

```
frontend/   页面与资源（无构建链）
backend/    服务与 Agent（FastAPI + 工具 + 门禁）
低空规则/    文件库（只读，原样保留，不改名不改结构）
```

配套：

- `docs/` 放架构、接口契约、ADR；`docs/api-contract.md` 是前后端唯一共同事实。
- `scripts/` 放开发与验证脚本（联调用），不参与打包。
- `data/` 只放运行时数据，可删可重建；`低空规则/` 只读。
- 根目录新增 `AGENTS.md`：目录地图、边界、命令、「新东西该放哪」。

前端拆为 `index.html`（骨架）+ `assets/app.css` + `assets/app.js`，
由后端在 `/assets` 下托管。仍是纯静态，不引入构建链。

## 备选方案与否决理由

| 方案 | 否决理由 |
|---|---|
| `apps/web` + `apps/api` + `packages/agent-core` | 只有一个前端一个后端，拆包只增加 import 路径和构建配置，没有第二个消费方 |
| 保持根目录平铺，只加文档 | 边界问题没解决，`app/` 与 `web/` 的歧义还在 |
| 前端引入 Vite/React | 原型阶段评审者需要「双击就能看」，构建链会挡住非技术评审人；等真上多页再迁移 |

## 影响

- 后端启动命令变为 `python backend/run.py`；门禁命令变为在 `backend/` 下
  `python -m tests.verify_gates`。
- `config.py` 的 `ROOT` 改为从 `backend/app/` 上溯两级；新增 `BACKEND_ROOT` 与 `CORPUS_DIR`。
- 前端引用改为相对路径 `assets/app.css` / `assets/app.js`，新增 `/assets` 静态挂载。
- `低空规则/` 目录**零改动**：不改名、不移动内容、不重排结构，仅在新文档中被标注为只读。

## 迁移验证

1. 门禁 `tests.verify_gates` 全部通过（不依赖模型）。
2. 起服务后 `/api/health`、`/`、`/api/clauses` 正常。
3. `node scripts/ui_check.js` 全流程通过，控制台无新错误。
