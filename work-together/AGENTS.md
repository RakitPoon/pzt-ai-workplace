# 工作区 agent 协作约定

本工作区可能由 DeepSeek / MiniMax / GPT 等 agent 先后接手。开工前先读、收工前必写，保证无缝切换。

## 明确禁止自行读取的文档

**当前清单为空，没有禁用文件。** 仅在用户明确指定时登记禁读文件及适用范围。开工前核对清单，已列入的文件不得自行打开或通过脚本、测试间接读取。

| 文件路径 | 禁读范围 | 允许的替代来源 | 登记日期 |
| --- | --- | --- | --- |

## 当前数据处理范围（2026-12-16 用户确认）

先只处理 202611 报告月，业务数据取自主项目下这两份原始导出。

- IFIR　`LCB-NB-field-data/rawdata/IFIR_PANEL_CSOT_NB_202611_20261207_080653.csv`
- RA　`LCB-NB-field-data/rawdata/RA_PANEL_CSOT_NB_202611_20261207_093354.csv`

暂不处理久远数据，不主动回溯历史台账或重算往期。脚本和测试运行前先确认其数据来源。两份导出不足以计算的同期、累计或跨月指标先注明缺口，不自动补读历史数据。用户调整任务范围时同步更新本节，历史文件不因此列入禁读清单。

2026-12-16 用户明确要求建立 `run_all.py` / `build_ppt.py` 并试跑一次。该次 `run_all` 的既有 ETL 读取了 `present-dataframe.xlsx` 与 `data/history/nb_fixed_y26.csv` 并刷新了正式 JSON/HTML/Excel/PPTX；这属于当次试跑授权，不自动扩大为新增其他月份 rawdata、重算历史原始明细或 `build_history` 换源。

## 开始任务前
1. 完整读 `HANDOFF.md`（当前状态、待办、未提交改动，唯一的当前真相）。
2. 读 `worklog/<当前月份>.md` 顶部最新 2 条（一般前 150 行即可）。不要默认通读历史。
3. 主项目仓库是 `LCB-NB-field-data`（单层目录）。执行：
   - `git status --short`
   - `git log -3 --oneline`
   并与 `HANDOFF.md` 的“未提交改动”核对，确认没有上一任留下的未完成工作。
4. 按任务需要再读 README / SPEC / 代码的相关部分。历史细节用关键词 grep 定位后按行读；完整 diff 用 `git show <commit> -- <path>` / `git diff`，不要整篇读日志或大 JSON。

## 结束 / 交接任务前
1. 在 `worklog/<当前月份>.md` 顶部插入一条新记录（最新在前，单条 ≤60 行）。
2. 更新 `HANDOFF.md`：当前状态、进行中、待办、最近记录、最后更新。
3. 必须写明：任务、agent、基线 commit（及是否有未提交改动）、改动文件、精简 diff 摘要、验证结果、遗留 / 下一步。
   - 已提交：写 commit hash + `git diff --stat` 摘要。
   - 未提交：写“未提交”+ 文件清单 + `git diff --stat`；下一位接手前先看 `git diff`。
   - 完整 diff 不贴进日志正文；**每次对话必须另存 patch 文件**（见下节“每次对话的 diff 产出”），并在条目中引用其路径。
   - 生成的二进制 / 产物只记路径 + 大小，不贴内容。
4. 历史条目只追加、不删除改写；旧结论有误时在新条目中纠正。

## 每次对话的 diff 产出（强制）

本工作区**每次对话（会话）结束前，必须产出当次改动的完整 diff** 并落盘，保证下一位可直接查看当次到底改了什么：

1. **范围**：本会话内由本 agent 产生的主项目仓库改动（`LCB-NB-field-data`），含新增（未跟踪）文件与二进制产物。
2. **文件**：`worklog/patches/<YYYY-MM-DD>-<NN>-<slug>.patch`（`<NN>` 为当日 worklog 条目序号，`<slug>` 用小写英文短横线）。
3. **生成方式**：
   - 未提交：`git -C <repo> diff --binary --output=<patch>`；若有未跟踪新文件，先 `git add -N <路径>` 纳入，生成后用 `git reset -- <同一批路径>` 还原 index（不动工作区文件）。
   - 已提交：`git -C <repo> show <commit> --binary --output=<patch>`。
4. **必须自检**：patch 生成后确认非空，且覆盖本次全部改动文件（patch 文件头清单与 `git status --short` 一致）。
5. **无改动也要留痕**：本会话未改动主项目时，在 worklog 条目显式写“本次无主项目改动”，不留空。
6. **非 git 文件**：`AGENTS.md` / `HANDOFF.md` / `worklog/` 不在 git 内，其改动由 worklog 条目记录（文件清单 + 行数），不进 patch。
7. **不贴正文**：patch 只落盘；回复与日志正文只写路径 + `git diff --stat` 摘要，不粘贴 diff 内容。

## 上下文预算
- `HANDOFF.md` ≤120 行，作为唯一当前入口；`worklog/` 是按月历史，不整读。
- 日志按月分文件且最新在前；跨月只查 `HANDOFF.md` 和当前月。
- 任务中断时：先把“做到哪 / 下一步命令”写进 HANDOFF 与 worklog，再结束。
