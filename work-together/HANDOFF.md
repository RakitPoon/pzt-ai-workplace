# 工作区交接单（HANDOFF）

> 最后更新 2026-12-17 15:55（UTC+8）· 更新者 MiniMax（Claude Code）
> 本文件是当前状态的唯一入口（≤120 行）。历史细节见 `worklog/<YYYY-MM>.md`。
> 协作规则（读什么、写什么）见 `AGENTS.md`。

## 当前处理范围（优先遵循 2026-12-16-14 的用户澄清）

- **目前没有禁用文件。** 工作区 `AGENTS.md` 已预留空清单。先不处理久远数据。仅使用 `LCB-NB-field-data/rawdata/` 下两份 202611 原始导出。
- IFIR 用 `IFIR_PANEL_CSOT_NB_202611_20261207_080653.csv`，RA 用 `RA_PANEL_CSOT_NB_202611_20261207_093354.csv`。
- 料号处理可在核实两文件齐备后用 `python -B src/build_pn_mapping.py --month 202611`。目前的全量 ETL、历史重建和完整回归测试会访问其他时期，暂不运行。IFIR PRC 与 ROW 固定月不同，勿将两者直接相加作为当月 MIX。不要从旧表补算同比或累计。

## 新 agent 起步顺序
1. 读完本文件。
2. 读 `worklog/2026-12.md` 顶部最新 2 条。
3. 在 `work-together/` 下执行 `git status --short`、`git log -3 --oneline` 和 `git log -3 --oneline -- LCB-NB-field-data/`，核对第 4 节。
4. 按任务只读 README / SPEC / 代码的相关片段；不要整读大 JSON / HTML 或历史日志。

## 1. 工作区地图
- `LCB-NB-field-data/` 是 `RakitPoon/pzt-ai-workplace` 的普通目录，路径为 `work-together/LCB-NB-field-data/`。统一使用 `main`；业务脚本仍在项目目录运行。
  - 规则：`SPEC.md`、`config/rules.yaml`；说明：`README.md`（描述的是最终形态，部分尚未实现）。
  - 数据链路　`rawdata/` → `src/etl.py` → `data/processed/field_data_202611.json` → `src/build_html.py` + `src/dashboard/` → `output/`。
  - 模板（只读）：`present-dataframe.xlsx`、`LCB &CSOT Bi week Meeting field data.pptx`。
  - `github-src/ppt-master/` 为可选的本机参考仓库，保留原目录并忽略。固定版本链接见项目 README。后续在该外部仓库执行 PPT 任务前仍先读其 AGENTS 和技能说明。
- `IFIR/` 是同一仓库中的独立历史材料区，仍按任务范围隔离，不自动读取、重算或修改。
- `AGENTS.md`、`HANDOFF.md` 和 `worklog/` 同属外层仓库，单独记录，主项目 patch 仅限项目路径。

## 2. 目标（一句话）
以统一 JSON 快照驱动 CSOT × Lenovo NB 对外离线 HTML 看板、客户 PPTX（52 图）与内部 Excel 台账。

## 3. 当前状态（2026-12-17-03 统一仓库，主项目已推送）
- GitHub `main` 的 `da27f74` 将旧指针替换为 32 个普通文件，项目树 `77ea283`。其他电脑在干净的 main 上 `git pull --ff-only`，首次用 `git clone https://github.com/RakitPoon/pzt-ai-workplace.git`。
- 报告月 `202611`；固定月：IFIR PRC 2026-07、ROW / MIX 2026-06；RA PRC / ROW / MIX 均为 2026-09。
- 202611 原始 CSV 为 IFIR 4,753 行、RA 8,074 行。JSON 757,536 B（84 组 series）、Excel 276,168 B、HTML 377,103 B。
- 对外入口 `output/LCB_NB_Field_Data_Monitor_202611.html`。MiniMax 风格，内嵌字体，四个页面。由 202611 快照按字段筛选生成，含 72 个分区和两组 MIX，去除内规竞手、质量守卫、对账和文件路径。保留料号、机种、整机与工厂明细。未外发。
- 7 项超标预警可跳转。多维趋势可导出单图、合并六分区、月度明细、Top 5 及机种检索结果。机种汇总按指标与定稿月分开，IFIR PRC 和 ROW 不跨月合计。分区历史曲线覆盖全部机种。
- 标准版 PPTX 保留（5,606,843 B，9 页 / 52 图 / 52 个内嵌 chartN.xlsx / 0 个外链）。v2 与正式版 Git 对象相同，删除副本已提交。
- 第 13 版已更新 `config/pn_csot_mapping.csv`（162 个料号，LTPS 116、a-Si 39、Oxide 4、OLED 1、IJP OLED 1、未分类 1）、规则、代码和测试。Q1、Q2 暂行，Q3–Q5 已确认，Q6 仅 SD10Q67046 → MNE007JA1-1 已确认。
- `src/build_ppt.py`、`src/run_all.py` 已实现；`run_all` 串联 ETL → HTML → PPT，已用 202611 试跑。PPT 模板实测 9 页、52 个图表（原均为外链、0 个内嵌 xlsx），首页 3 张表。
- 数据契约：JSON 含 `drilldown.ifir_csot_model`（77 型号）/ `ra_csot_model`（109 型号）、`ifir_pn` / `ra_pn` 的 `pn_type` / `csot_model` / `csot_family` / `size_inch` / `resolution`、`quality_guard.resolution_conflicts`、`meta.pn_mapping`；字段来源与聚合口径见 `SPEC.md` §3.1。
- quality_guard：unclassified 1（仅 `5D11F52371` HKC FRU；`SD11V24541 / MNG001DZ1-1` 现归 IJP OLED）；zero_denom_claims 14；low_volume_alerts 13；chromebook 4；excel_audit_diffs 58（EXACT 21 / CORRECTED_FROM_RAW 29 中 26 已采纳、3 待复核 / NEW_MONTH_ADDED 8）；resolution_conflicts 1（`5D10V42638 / MND307DA1-2`：编码 D→WQXGA 与描述 WQHD 不一致）。
- 首次确认的 29 条历史值见 `config/approved_corrections.csv`，按原值与新值匹配。复跑时采用一致的决定，数值变化则重新待复核。Excel 审计页 M 列为采纳日期。
- `data/history/nb_fixed_y26.csv` 存历史定稿汇总（2,493 组，原始档案实测在单层 `IFIR/`）。已重算 Y26 关账月 IFIR 1–6 月、RA 4–9 月。内部快照及 Excel `Monthly_Balance` 保留 12 组平衡结果，旧 9 处 NaN 已改为 null。
- 6 月 IFIR 的 PRC 来自 202610，ROW 来自 202611。原 Consumer PRC 总分差 8,741 台/3 件已消除。MIX IFIR 427.16，RA 161.73，YTD 各 445.52 / 146.22 DPPM。Y24、Y25 沿用模板。
- 第 16 次试跑已按当前规则刷新正式 JSON / HTML / Excel / PPTX，第 13 版 Q1–Q6 规则已进入正式产物。PPT 呈现修订：23 个旧 `Y25 target` 图例规范为 `Y26 target`；所有超标段落追加影响机种（模板原仅第 9 页有示例）；`a-Si Commercial PRC IFIR` 模板缺分类引用，已补 Jan–Dec。
- 第 17 验收版：第 2–7 页六宫格中，固定月超标或 YTD YTY 上升（`yty_pct` < 0）的 BU×地区单元，显示失效数最高的影响机种及贡献 DPPM；贡献 = 该机种固定月失效数 ÷ 该单元固定月总数 × 1,000,000（固定月口径；历史月份无 `MODEL` 粒度）。共 13 个单元（9 个仅 YTY↑、4 个超标、1 个重叠）；第 8–9 页未改。
- 用户于 2026-12-16 23:26 验收 v2；第 16/17 版呈现口径（`Y26 target` 图例、超标/YTY↑ 影响机种及固定月贡献 DPPM、第 8–9 页原口径）按 v2 确认。

## 4. 进行中 / 未提交改动（下一位动手前先核对）
- 主项目已从独立仓库 `a8636b3` 提交 14 项至 `898d13d`，再以普通目录并入上层 `1050d7f` → `da27f74`。无待提交的业务改动。原 7 次提交已在原机 `.lcb-migration-local/LCB-NB-field-data-898d13d.bundle` 完整备份，原 Git 目录保存在同级 `git-dir-898d13d/`。
- **仅原开发机** 若父仓库 HEAD 仍为 `1050d7f`，先在 `work-together/` 运行 `python -B .lcb-migration-local/sync_main.py`。本次环境不能写上层 `.git`，原机文件已就位。脚本只在分支、基线、暂存区、远端及文件内容核验通过后对齐本地 HEAD 和索引，不覆盖工作文件。若有变化则先检查 `git status`。其他电脑无需该脚本。
- 主项目已核验 32 文件树、看板 5 项测试、PPTX 与 Excel 压缩包完整性和旧空指针快进。未重算 ETL 或历史。已有同名独立项目的电脑应先保留本机文件，避免覆盖。
- 补丁及核验见 2026-12-17-03。外层原有未跟踪文件和同级 `awesome-design-md` 不在本次变更内。
- **2026-12-17-04 接手核对（MiniMax）**：本机 HEAD = origin/main = `cabe18a`（`da27f74` 之上多一条交接文件与补丁提交），主项目已跟踪文件无修改，`git diff -- LCB-NB-field-data/` 为空。本机无 `.lcb-migration-local/`，上面的 `sync_main.py` 不适用。
- **未跟踪、待用户确认**：`LCB-NB-field-data/output/LCB_NB_Field_Data_Monitor_202611 - 副本.html`（377,085 B，12:39 生成），与正式看板仅差 3 行品牌文案（`CSOT × LCB · 市场数据 2026-11`、页头 `CSOT × LCB`、`市场数据总览`）。未删、未提交、未改；文案源在 `src/dashboard/index.html` 第 7/30/48 行，重跑 `build_html.py` 会覆盖产物。
- **待处理隐患**：`work-together/awesome-design-md` 仍是 gitlink（mode 160000，`f263c87`）且无 `.gitmodules`，GitHub 侧断链；本机目录已于 2026-12-17 15:25 前后由用户填充（自带 `.git`，HEAD `f263c87`），`design-md/` 可读。本机环境为 Python 3.13.5 + pandas 3.1.2（原机 3.12.3 + pandas 2.2.2），重跑 ETL 前先隔离试跑比对或用 venv 固定版本。
- **2026-12-17-05 风格预览 demo（未提交、待用户验收）**：主项目新增 `LCB-NB-field-data/demo/`（13 个文件，含 403,070 B 的 `LCB_NB_Field_Data_Monitor_202611_DEMO.html`、`build_demo.py`、换肤后的 `dashboard.css` / `charts.js`、DM Mono 字体与两份 OFL 许可、`screenshots/` 三张对比图）。`src/`、`output/` 与既有文件均未改动；`build_demo.py` 从不调用 `build_html()`。补丁 `worklog/patches/2026-12-17-05-style-preview-demo.patch`（1,645,469 B）。
- 交接文件 `worklog/2026-12.md`（04、05 条目）与本文件本次改动**未提交**。

## 5. 待办（Active）
- [x] 已按方案 A 统一管理主项目并推送至私有 main（2026-12-17-03）。原开发机若仍是旧索引，见 §4。
- [x] 202611 对外看板、预警、机种检索、CSV、字体和新测试随 `da27f74` 一并推送。
- [x] Y26 关账历史重算及零分母修复（11）。完整回归在恢复历史任务时再运行。
- [ ] 用户选择使用重算值，旧确认仍保留，3 项重新待复核。查看 `Audit_Summary` N 列第 48、50、52 行。总计 425.01 → 427.16，LTPS 578.74 → 576.47，a-Si 306.21 → 306.20 DPPM。勿直接覆盖历史决定。
- [ ] 第 13 版分类后，历史未分类剩 HKC 和两例供应商不明的 MECH_ASM。保留排除，等用户查明。
- [x] PPT 路线 A 完成（`2026-12-16-16`）：补 `build_ppt.py` / `run_all.py`，试跑 52 图、内嵌 chartN.xlsx；PowerPoint 打开、图表内嵌数据、交付检查与回归测试均通过。
- [x] 用户已验收 v2（`2026-12-16-18`）：确认 `Y25→Y26` 目标图例、超标/YTY↑ 影响机种与贡献 DPPM（固定月、top1）、第 8–9 页原口径；3/5/7 页顶部换行未遮挡图表。
- [x] 标准 PPTX 已用 v2 替换，全部改动已提交 → commit `a8636b3`（备注 `deepseek 1216完成初版闭环`）；工作区干净。
- [x] 对齐 SPEC 与 `etl.py`（`2026-12-16-04` 完成）。
- [x] 提交上述改动 → commit `37e3622`（`2026-12-16-07`，工作区已干净）。
- [x] 修复并列取值排序不稳定（`2026-12-16-06`）：5 处 `sort_values` 改为 `kind="stable"`，连续 5 次运行 JSON 完全一致；口径见 `SPEC.md` §3.1。
- [x] 已按用户回复记录 Q1–Q6。分辨率码 H/Z 与技术码 Z 分开；IJP OLED 单列、未设目标，LCD 含 Oxide，同比严格同期。
- [ ] `LCB-NB-field-data/Q6_model_todo.md` 本期仅核 01–07、10–14、26–40 共 27 个 NB 料号，另有 58–59 两个版本尾码、63–64 两个 Chromebook 备查。其他编号暂停。候选需用户确认后才采用。
- [x] 首次复核 29 条 `CORRECTED_FROM_RAW` 对账差异是否合理。202611 台账 `Audit_Summary` 按 L 列筛选，原表第 48、49 行为 MIX IFIR / RA。
- [x] 初版闭环已提交（`a8636b3`）；后续任务完成后仍建议及时提交。
- [ ] 看板风格预览 demo 待用户验收（`LCB-NB-field-data/demo/`，2026-12-17-05）。验收后再把 `demo/dashboard.css`、`demo/charts.js` 写回 `src/dashboard/`，`src/build_html.py` 补 `__DM_MONO__` 替换并纳入 DM Mono 字体与许可；DEMO 标识条与标题后缀不进正式产物。待定：KPI 第四张卡（RA 分区 5/6、83.3%）是否加琥珀色顶线。

## 6. 最近记录
- `2026-12-17-05` MiniMax（Claude Code）按用户确认的方案（Databricks 色板与字体 + IBM Carbon 语义色 + Stripe 数字规范）产出看板风格预览 demo，放入主项目 `LCB-NB-field-data/demo/`（13 文件，未提交），正式流程未动。内嵌数据与正式看板逐字节一致，五个页面与 390px 视口无头渲染无控制台报错；本机无 node，`tests/check_dashboard.cjs` 未跑。详见 §4、§5 与 worklog。
- `2026-12-17-04` MiniMax（Claude Code）接手交接核对并向用户汇报：HEAD = origin/main = `cabe18a`，主项目树 `77ea283`、32 文件、产物哈希与 HEAD 一致；本次无主项目改动，未跑 ETL / run_all / 测试，未生成 patch。发现未跟踪的 LCB 品牌变体 HTML、`awesome-design-md` 断链 gitlink、本机 pandas 3.x 差异，详见 §4 与 worklog。
- `2026-12-17-03` GPT（Codex）完成主项目提交、备份、统一目录和 GitHub 发布。内层 `898d13d`，外层 `da27f74`，旧机本地 Git 元数据的限制见 §4。
- `2026-12-17-02` GPT（Codex）核实外层 push 成功，主项目仅登记指针且无远端。本次无主项目改动，详见当月日志。
- `2026-12-17-01` GPT（Codex）交付 202611 对外离线看板。核对 109 个华星机种、423 条分区明细、229 组机种指标与定稿月汇总，浏览器验证通过。主项目 13 个文件未提交。
- `2026-12-16-20` MCode 接手交接：核对 HANDOFF、worklog、仓库与产物一致（HEAD `a8636b3`，工作区干净）；今日 GPT 负责 09–14、DeepSeek 负责 15–19；本次无主项目改动。
- `2026-12-16-19` 用 v2 替换标准 PPTX，全部改动提交 → commit `a8636b3`（`deepseek 1216完成初版闭环`）；工作区干净，按用户要求未再验证。
- `2026-12-16-18` 用户验收 v2，确认归因口径；功能与测试已跑通，剩余标准 PPTX 替换、提交及业务待办。
- `2026-12-16-17` 六宫格归因规则：超标或 YTY↑ 单元显示主影响机种与贡献 DPPM；输出验收版 v2，标准 PPTX 未覆盖。
- `2026-12-16-16` 实现 run_all / build_ppt 并试跑：52 图各内嵌 chartN.xlsx、首页 3 表与 9 页结论刷新；12 项测试全过；试跑产物为最新正式版，详见 worklog。
- `2026-12-16-15` 接手核对与开工准备：主仓库状态与交接一致，环境与两份 CSV 已核验；无主项目改动，等待用户指定任务。
- `2026-12-16-14` 用户澄清目前没有禁用文件，先不处理久远数据。工作区规则预留空清单，明确 202611 IFIR、RA 两份 CSV。Q6 增加本期编号索引。
- `2026-12-16-13` 完成 Q1–Q6 规则、料号映射和清单。中断时正式报表未更新。数据范围以 14 最新澄清为准。
- `2026-12-16-12` 已按 SPEC 列出 Q1–Q6，等待用户答复。当前规则、工作区未提交状态、3 项待复核均不变。
- `2026-12-16-11` 重建历史、平衡检查、修复 NaN，3 项重新待复核。详见 `worklog/2026-12.md`。
- `2026-12-16-10` 按用户要求采纳 29 项新值，保留原账与审计轨迹，交接记录于下一任务开始时补齐。
- `2026-12-16-09` 定位审计入口（Excel 末表 `Audit_Summary`、看板「数据质量守卫」第 5 项），本次无主项目改动，既存删除及待办不变。
- `2026-12-16-08` 项目接手核验，纠正路径与实际 Git 状态，隔离复跑及数据风险见 `worklog/2026-12.md`。
- `2026-12-16-07` 提交 SPEC/etl 对齐与确定性排序 → commit `37e3622`，工作区干净 → `worklog/2026-12.md`
- `2026-12-16-06` 修复并列排序不稳定（确定性排序，连续 5 次运行一致） → `worklog/2026-12.md`
- `2026-12-16-05` 写入“每次对话必须产出 diff”规则（`AGENTS.md` 新增一节）并产出本会话 patch → `worklog/2026-12.md`
- `2026-12-16-04` 对齐 SPEC 与 `etl.py`（新增 CSOT 型号聚合 / 分辨率冲突，沙箱验证零回归），改动未提交 → `worklog/2026-12.md`
- `2026-12-16-03` 提交遗留 dirty 改动 → commit `9fde746`，工作区干净 → `worklog/2026-12.md`
- `2026-12-16-02` 接手只读复核基线（无项目改动），等待用户指示 → `worklog/2026-12.md`
- `2026-12-16-01` 建立交接机制 + 基线核实 → `worklog/2026-12.md`

## 7. 关键约束与上下文提示
- 原始数据 `rawdata/` 与模板 xlsx / pptx 只读保留；未分类料号不得静默并入汇总。
- 口径见 `SPEC.md` 与 `rules.yaml`。正式产物已由 16 试跑读取 `present-dataframe.xlsx` 与历史汇总 CSV 后刷新；不因此扩大为新增其他月份 rawdata、重算历史原始明细或 `build_history` 换源。
- 大文件约 JSON 758 KB、HTML 377 KB、PPTX 5.6 MB。用 `python` / `grep` 抽取字段，勿整篇读入。
- DSH 当前沙箱下 `run_all` 写入项目输出需临时完全权限（本次已授权）；普通终端运行 `python` 不受此限。
- 每次对话结束必须产出当次改动 diff → `worklog/patches/<日期>-<NN>-<slug>.patch`（规则见 `AGENTS.md`“每次对话的 diff 产出”）。
