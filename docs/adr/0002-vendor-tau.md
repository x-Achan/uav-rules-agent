# ADR 0002 · tau harness 以 vendored fork 方式纳入后端

- 状态：已采纳
- 日期：2026-12-01

## 背景

Agent 运行时（模型调用循环、工具调度、消息压缩、终止条件）最初来自 HuggingFace 的
[tau](https://github.com/huggingface/tau)（MIT，v0.4.12），当时以 `pip install --no-deps -e ./tau-src`
的方式安装在仓库根目录。

两种情况同时存在：

1. 目录游离在 `frontend/` / `backend/` / `低空规则/` 三区之外，`AGENTS.md` 的目录地图里没有它，
   读代码的人无法判断它是依赖还是自有代码。
2. **后续需要修改它的内部逻辑**（工具调用超时、上下文压缩策略、循环终止判定），
   这些改动不属于「配置」而属于「改框架行为」。

只要第 2 点成立，它就不能再以「第三方依赖」的方式管理。

## 决策

把 tau 作为 **vendored fork** 放进 `backend/vendor/tau/`：

- **纳入外层版本控制**：它是普通目录，改动随项目一起 commit / review / 回滚。
- **移出上游 `.git`**：嵌套 git 仓库会让外层仓库只记录一个 commit 指针（gitlink），
  目录内代码完全不入库，clone 后得到空目录。上游元数据备份在仓库外。
- **editable 安装**：`pip install --no-deps -e ./backend/vendor/tau`，改源码立即生效，不需要重装。
- **记录上游基线**：v0.4.12 @ `775ed05`，写在 `AGENTS.md` 与 `requirements.txt` 注释里，
  这是将来升级时唯一可对照的锚点。
- **commit 约定**：改 tau 的提交用 `tau:` 前缀，`git log --grep '^tau:'` 可列出全部本地修改。

分层边界不变：`backend/app/` 是应用层，只调用 `AgentHarness` / `AgentTool` 的公开接口；
`backend/vendor/tau/` 是框架层。**应用逻辑不写进 vendor。**

## 备选方案与否决理由

| 方案 | 否决理由 |
|---|---|
| PyPI 依赖 `tau-ai==0.4.12` | 无法修改内部逻辑（需改的地方正是 harness 核心）。已验证该方案能跑通门禁，但满足不了后续需求 |
| git submodule 指向上游 | 改代码要在 detached HEAD 上工作，提交无处可去（本地无 fork remote），协作方还要 `--init` 才能跑 |
| fork 到自己 GitHub 后用 `git+https://...` 安装 | 最规范，但要求现在就有可写的远端仓库；单人原型阶段引入额外的 push / 同步流程，收益不抵成本。将来有 CI 或多人协作时可迁移到这个方案 |
| 继续放在仓库根 `tau-src/` | 不解决归属问题；且根目录已明确为三区结构 |

## 影响

- 仓库体积增加约 9.5 MB（其中 `src/` 3.3 MB，其余为上游的 tests / website / dev-notes）。
  如需瘦身，可在 `backend/vendor/tau/` 内删除 `website/`、`dev-notes/`、`tests/`，
  但保留 `src/`、`pyproject.toml`、`LICENSE`。
- 升级上游成为手工流程：拉新版本 → 与 `775ed05` 做 diff → 迁移本地改动。改动越多，成本越高，
  因此修改应尽量收敛在少数文件、并保持 `tau:` 前缀记录。
- `verify_gates.py` 会真实走 harness，任何对 tau 的修改都应先跑一遍门禁。
