# 工作区交接单（HANDOFF）

<<<<<<< HEAD
> 最后更新 2026-12-17 15:55（UTC+8）· 更新者 MiniMax（Claude Code）
=======
> 最后更新 2026-12-18 05:28（UTC+8）· 更新者 DeepSeek（标题与全量明细）
>>>>>>> e33d27adfa0fb905061636c164f79f1312748d7e
> 本文件是当前状态的唯一入口（≤120 行）。历史细节见 `worklog/<YYYY-MM>.md`。
> 协作规则（读什么、写什么）见 `AGENTS.md`。

## 当前处理范围（2026-12-16-14、2026-12-17-08/10、2026-12-18-01）

- **目前没有禁用文件。** 工作区 `AGENTS.md` 已预留空清单。先不处理久远数据。仅使用 `LCB-NB-field-data/rawdata/` 下两份 202611 原始导出。
- IFIR 用 `IFIR_PANEL_CSOT_NB_202611_20261207_080653.csv`，RA 用 `RA_PANEL_CSOT_NB_202611_20261207_093354.csv`。
- 08–11 已完成两颗 Touch、Touch FRU/Lab/LB/LBO 与 5 开头 PENDING 的数据收口；12 仅调整 HTML 显示（标准 OLED/WPE 隐藏，IJP OLED 保留）。仍只读取 202611 两份导出、项目模板与既有 Y26 汇总，未读其他月份原始明细。勿自行重建历史或扩大月份。IFIR PRC 与 ROW 固定月不同，勿直接相加作为当月 MIX。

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

## 3. 当前状态（2026-12-18-02 标题与全量明细）
- 用户确认 `5T51U36693`、`5D10S40168` 为 Touch（RA 29 件 / 292 MM、IFIR 3 件 / 13 台），不计入 LTPS、LCD 和 MIX。Touch FRU、Lab（莱宝高科，含 Lab/Laibao/LB/LBO）和 5 开头待定料号排除规则已确认并在 11 落地。
- 当前映射 162 项：LTPS 97、a-Si 39、Oxide 4、OLED 1、IJP OLED 1、PENDING 14、TOUCH 5、UNCLASSIFIED 1。当前产物 JSON 757,475 B、HTML 373,887 B、Excel 276,273 B、PPTX 5,606,820 B；保留 IBM Carbon 浅色四页看板和 IBM Plex Sans。
- 12/02 看板：页签与页头标题为“市场数据”；隐藏标准 `OLED` 与 `WPE009Z21-1`，保留 `IJP OLED`；术语 `定稿→fix`、`索赔→失效`、`出货量→volume`；趋势 tooltip 失效红 / volume 蓝；趋势明细与 CSV 为 fix 月全部华星型号 × 整机机型（含零失效）。
- GitHub `main` 的 `da27f74` 将旧指针替换为 32 个普通文件，项目树 `77ea283`。其他电脑在干净的 main 上 `git pull --ff-only`，首次用 `git clone https://github.com/RakitPoon/pzt-ai-workplace.git`。
- 报告月 `202611`；固定月：IFIR PRC 2026-07、ROW / MIX 2026-06；RA PRC / ROW / MIX 均为 2026-09。
- 202611 原始 CSV 为 IFIR 4,753 行、RA 8,074 行。
- 对外入口 `output/LCB_NB_Field_Data_Monitor_202611.html`。单文件内嵌字体、许可和图表；标准 OLED/WPE 不展示，含可见技术的分区序列、LCD 汇总和两组 MIX；去除内规竞手、质量守卫、对账和文件路径。保留料号、机种、整机与工厂明细。未外发。
- 当前 5 项超标预警可跳转（OLED 两项隐藏后由 7 项减少）。多维趋势可导出单图、合并六分区、当月华星机种失效明细及机种检索结果 CSV。机种汇总按指标与 fix 月分开，IFIR PRC 和 ROW 不跨月合计。分区历史曲线覆盖全部机种。
- 第 13 版 Q1–Q6 规则保留；Q6 仅 `SD10Q67046 → MNE007JA1-1` 已确认，编号 21/25 已确认 Touch，11 将 12、18、19、29、37、38、39、42、51、52、53、55、56 按 Touch 排除，本期补型号任务 27→22。`src/build_ppt.py`、`src/run_all.py` 已实现；PPT 为标准版 9 页 / 52 图 / 52 个内嵌 chartN.xlsx / 0 个外链。
- 数据契约：JSON 含 `drilldown.ifir_csot_model`（77 型号）/ `ra_csot_model`（109 型号）、`ifir_pn` / `ra_pn` 的 `pn_type` / `csot_model` / `csot_family` / `size_inch` / `resolution`、`quality_guard.resolution_conflicts` / `market_exclusions` / `history_exclusions`、`meta.pn_mapping`；字段来源与聚合口径见 `SPEC.md` §3.1。
- quality_guard：unclassified 1（仅 `5D11F52371` HKC FRU；`SD11V24541 / MNG001DZ1-1` 现归 IJP OLED）；zero_denom 12；low_volume 13；market_exclusions 17（RA 12 PENDING + 5 TOUCH，2 件 / 16 MM）；history_exclusions 57（37 PENDING、18 TOUCH、2 UNCLASSIFIED）；excel_audit_diffs 58（EXACT 23 / CORRECTED 27 中 18 已采纳、9 待复核 / NEW 8）；resolution_conflicts 1（`5D10V42638 / MND307DA1-2`：编码 D→WQXGA 与描述 WQHD 不一致）。
- 首次确认的 29 条历史值见 `config/approved_corrections.csv`，按原值与新值匹配。复跑时采用一致的决定，数值变化则重新待复核。Excel 审计页 M 列为采纳日期；当前 9 条待复核。
- `data/history/nb_fixed_y26.csv` 存历史定稿汇总（2,493 组，原始档案实测在单层 `IFIR/`）。已重算 Y26 关账月 IFIR 1–6 月、RA 4–9 月。内部快照及 Excel `Monthly_Balance` 保留 12 组平衡结果，旧 9 处 NaN 已改为 null。
- 6 月 IFIR 的 PRC 来自 202610，ROW 来自 202611。原 Consumer PRC 总分差 8,741 台/3 件已消除。当前 MIX IFIR 438.01、RA 144.25 YTD DPPM；固定月 427.16 / 161.53。Y24、Y25 沿用模板。
- 11 已刷新正式 JSON / Excel；12 仅重建 HTML，PPTX 未动。PPT 呈现修订：23 个旧 `Y25 target` 图例规范为 `Y26 target`；所有超标段落追加影响机种（模板原仅第 9 页有示例）；`a-Si Commercial PRC IFIR` 模板缺分类引用，已补 Jan–Dec。
- 第 17 验收版：第 2–7 页六宫格中，固定月超标或 YTD YTY 上升（`yty_pct` < 0）的 BU×地区单元，显示失效数最高的影响机种及贡献 DPPM；贡献 = 该机种固定月失效数 ÷ 该单元固定月总数 × 1,000,000（固定月口径；历史月份无 `MODEL` 粒度）。共 13 个单元（9 个仅 YTY↑、4 个超标、1 个重叠）；第 8–9 页未改。
- 用户于 2026-12-16 23:26 验收 v2；第 16/17 版呈现口径（`Y26 target` 图例、超标/YTY↑ 影响机种及固定月贡献 DPPM、第 8–9 页原口径）按 v2 确认。

## 4. 进行中 / 未提交改动（下一位动手前先核对）
<<<<<<< HEAD
- 主项目已从独立仓库 `a8636b3` 提交 14 项至 `898d13d`，再以普通目录并入上层 `1050d7f` → `da27f74`。无待提交的业务改动。原 7 次提交已在原机 `.lcb-migration-local/LCB-NB-field-data-898d13d.bundle` 完整备份，原 Git 目录保存在同级 `git-dir-898d13d/`。
- **仅原开发机** 若父仓库 HEAD 仍为 `1050d7f`，先在 `work-together/` 运行 `python -B .lcb-migration-local/sync_main.py`。本次环境不能写上层 `.git`，原机文件已就位。脚本只在分支、基线、暂存区、远端及文件内容核验通过后对齐本地 HEAD 和索引，不覆盖工作文件。若有变化则先检查 `git status`。其他电脑无需该脚本。
- 主项目已核验 32 文件树、看板 5 项测试、PPTX 与 Excel 压缩包完整性和旧空指针快进。未重算 ETL 或历史。已有同名独立项目的电脑应先保留本机文件，避免覆盖。
- 补丁及核验见 2026-12-17-03。外层原有未跟踪文件和同级 `awesome-design-md` 不在本次变更内。
- **2026-12-17-04 接手核对（MiniMax）**：本机 HEAD = origin/main = `cabe18a`（`da27f74` 之上多一条交接文件与补丁提交），主项目已跟踪文件无修改，`git diff -- LCB-NB-field-data/` 为空。本机无 `.lcb-migration-local/`，上面的 `sync_main.py` 不适用。
- **未跟踪、待用户确认**：`LCB-NB-field-data/output/LCB_NB_Field_Data_Monitor_202611 - 副本.html`（377,085 B，12:39 生成），与正式看板仅差 3 行品牌文案（`CSOT × LCB · 市场数据 2026-11`、页头 `CSOT × LCB`、`市场数据总览`）。未删、未提交、未改；文案源在 `src/dashboard/index.html` 第 7/30/48 行，重跑 `build_html.py` 会覆盖产物。
- **待处理隐患**：`work-together/awesome-design-md` 仍是 gitlink（mode 160000，`f263c87`）且无 `.gitmodules`，GitHub 侧断链；本机目录已于 2026-12-17 15:25 前后由用户填充（自带 `.git`，HEAD `f263c87`），`design-md/` 可读。本机环境为 Python 3.13.5 + pandas 3.1.2（原机 3.12.3 + pandas 2.2.2），重跑 ETL 前先隔离试跑比对或用 venv 固定版本。
- **2026-12-17-05 风格预览 demo（未提交、待用户验收）**：主项目新增 `LCB-NB-field-data/demo/`（13 个文件，含 403,070 B 的 `LCB_NB_Field_Data_Monitor_202611_DEMO.html`、`build_demo.py`、换肤后的 `dashboard.css` / `charts.js`、DM Mono 字体与两份 OFL 许可、`screenshots/` 三张对比图）。`src/`、`output/` 与既有文件均未改动；`build_demo.py` 从不调用 `build_html()`。补丁 `worklog/patches/2026-12-17-05-style-preview-demo.patch`（1,645,469 B）。
- 交接文件 `worklog/2026-12.md`（04、05 条目）与本文件本次改动**未提交**。
=======
- **02 完成**：标题改为“市场数据”，趋势明细/CSV 恢复全部华星型号（含零失效）。相对 HEAD `0a45435` 主项目 10 文件 +342/-249（含 01）；02 增量 7 文件 +22/-14，`worklog/patches/2026-12-18-02-title-all-models.patch`（基线 01）；当前整体 `worklog/patches/2026-12-18-02-current-uncommitted.patch`（556,151 B / 10 文件头）。未提交。
- `0a45435`（“调整html格式”）已包含 05/08/09/11 的数据/看板与旧补丁；05/08/10/11 旧补丁只作历史，不再按旧基线重放。外层 ` D ../README.md.txt` 及无关未跟踪项保留；本会话未运行 ETL/PPTX，仅重建 HTML。
- 索引为空；HEAD `0a45435`；原机迁移已执行，无需再运行 sync_main.py。当前主项目未跟踪文件为 0。
>>>>>>> e33d27adfa0fb905061636c164f79f1312748d7e

## 5. 待办（Active）
- [x] 12/02 已完成 HTML 调整（标题市场数据、OLED/WPE 隐藏、术语、tooltip 高亮、趋势明细含零失效型号与 CSV），20 项单测与 Chrome 57 份 CSV 回归通过。
- [x] 11 已修复 10 发现的 4 项单测失败；确认 `5D10S39795`、`5M11P35312` 及同类 LB/LBO 描述属莱宝 Touch，19 项单测和 Chrome 回归通过。
- [x] 08 已按确认排除 Q6 编号 21、25 两颗 Touch，19 项测试和 Chrome 90 份离线导出通过。两颗均未出现在当期两份导出；09 后另有 19 行重分类。
- [x] 用户确认 IBM Carbon 浅色。`python -B src/build_html.py --month 202611` 连续两次产物一致，5 项看板测试通过，Chrome 与 Edge 离线各核验 90 份 CSV、预警、机种检索和响应式布局。未运行 ETL 或历史回归。
- [x] 主项目已并入私有 main（2026-12-17-03），原机索引已对齐（04）。
- [x] 202611 对外看板、预警、机种检索、CSV、字体和新测试随 `da27f74` 一并推送。
- [x] Y26 关账历史重算及零分母修复（11）。完整回归在恢复历史任务时再运行。
- [ ] 用户选择使用重算值，旧确认仍保留；当前 9 项重新待复核（较 08 新增 6 项）。查看 `Audit_Summary` N 列。总计 425.01 → 427.16，LTPS 578.74 → 576.47，a-Si 306.21 → 306.20 DPPM。勿直接覆盖历史决定。
- [ ] 当前 UNCLASSIFIED 1（HKC）；PENDING 14（5 开头待定）；TOUCH 5（含 MECH_ASM 莱宝）。历史排除 2 例 UNCLASSIFIED，保留，等用户查明。
- [x] PPT 路线 A 完成（`2026-12-16-16`）：补 `build_ppt.py` / `run_all.py`，试跑 52 图、内嵌 chartN.xlsx；PowerPoint 打开、图表内嵌数据、交付检查与回归测试均通过。
- [x] 用户已验收 v2（`2026-12-16-18`）：确认 `Y25→Y26` 目标图例、超标/YTY↑ 影响机种与贡献 DPPM（固定月、top1）、第 8–9 页原口径；3/5/7 页顶部换行未遮挡图表。
- [x] 标准 PPTX 已用 v2 替换，全部改动已提交 → commit `a8636b3`（备注 `deepseek 1216完成初版闭环`）；工作区干净。
- [x] 对齐 SPEC 与 `etl.py`（`2026-12-16-04` 完成）。
- [x] 提交上述改动 → commit `37e3622`（`2026-12-16-07`，工作区已干净）。
- [x] 修复并列取值排序不稳定（`2026-12-16-06`）：5 处 `sort_values` 改为 `kind="stable"`，连续 5 次运行 JSON 完全一致；口径见 `SPEC.md` §3.1。
- [x] 已按用户回复记录 Q1–Q6。分辨率码 H/Z 与技术码 Z 分开；IJP OLED 单列、未设目标，LCD 含 Oxide，同比严格同期。
- [ ] `LCB-NB-field-data/Q6_model_todo.md` 本期补型号任务 22 个（7 主料 + 4 FRU + 11 MECH_ASM），另有 58–59 两个版本尾码、63–64 两个 Chromebook 备查；其他编号暂停。候选需用户确认后才采用。
- [x] 首次复核 29 条 `CORRECTED_FROM_RAW` 对账差异是否合理。202611 台账 `Audit_Summary` 按 L 列筛选，原表第 48、49 行为 MIX IFIR / RA。
- [x] 初版闭环已提交（`a8636b3`）；后续任务完成后仍建议及时提交。
- [ ] 看板风格预览 demo 待用户验收（`LCB-NB-field-data/demo/`，2026-12-17-05）。验收后再把 `demo/dashboard.css`、`demo/charts.js` 写回 `src/dashboard/`，`src/build_html.py` 补 `__DM_MONO__` 替换并纳入 DM Mono 字体与许可；DEMO 标识条与标题后缀不进正式产物。待定：KPI 第四张卡（RA 分区 5/6、83.3%）是否加琥珀色顶线。

## 6. 最近记录
<<<<<<< HEAD
- `2026-12-17-05` MiniMax（Claude Code）按用户确认的方案（Databricks 色板与字体 + IBM Carbon 语义色 + Stripe 数字规范）产出看板风格预览 demo，放入主项目 `LCB-NB-field-data/demo/`（13 文件，未提交），正式流程未动。内嵌数据与正式看板逐字节一致，五个页面与 390px 视口无头渲染无控制台报错；本机无 node，`tests/check_dashboard.cjs` 未跑。详见 §4、§5 与 worklog。
- `2026-12-17-04` MiniMax（Claude Code）接手交接核对并向用户汇报：HEAD = origin/main = `cabe18a`，主项目树 `77ea283`、32 文件、产物哈希与 HEAD 一致；本次无主项目改动，未跑 ETL / run_all / 测试，未生成 patch。发现未跟踪的 LCB 品牌变体 HTML、`awesome-design-md` 断链 gitlink、本机 pandas 3.x 差异，详见 §4 与 worklog。
=======
- `2026-12-18-02` DeepSeek 将页签/页头标题改为“市场数据”，趋势明细与 CSV 恢复全部华星型号（含零失效）；20 项单测、Chrome 57 CSV 回归通过。
- `2026-12-18-01` DeepSeek 完成 HTML 调整：隐藏标准 OLED/WPE、术语 fix/失效/volume、tooltip 高亮、趋势明细改为当月华星机种失效并导出 CSV；20 项单测和 Chrome 51 CSV 回归通过。
- `2026-12-17-11` DeepSeek 确认 LAB/LB/LBO 属莱宝 Touch，修订规则/SPEC/Q6/回归，刷新 202611 映射与 JSON/Excel；19 项单测和 Chrome 90 CSV 回归通过。
- `2026-12-17-10` DeepSeek 接手核对：发现 09 后未入账的 Touch FRU/Lab、5 开头 PENDING 规则及四份产物刷新；19 项单测 4 失败，未改业务代码，补交接与快照补丁。
- `2026-12-17-09` GPT（Codex）按用户确认制定额度与上下文控制规则，详见 `AGENTS.md`，本次无主项目改动。
- `2026-12-17-08` GPT（Codex）排除两颗贴合产品并同步四份产物，核实仅 8 组关联序列变化，定稿月不变。未提交。
- `2026-12-17-07` GPT（Codex）审计「优化离线界面与趋势分析」：209 次模型请求、52 张截图、约 2,775 万累计 token（含约 2,705 万缓存输入）。未发现整张业务表输出；主要为截图、长上下文和重复工具/文档回显。详见当月 07。
- `2026-12-17-06` GPT（Codex）核实 4–6 月数据变化来源，整理 36 个料号、101 条既存汇总。未改业务数据与看板。
- `2026-12-17-05` GPT（Codex）完成 IBM Carbon 四页看板，7 项预警与六分区趋势分别支持在 1366 × 768 同屏查阅。主项目未提交，12 文件 +1068/-896。补丁正反向核验通过。
- `2026-12-17-04` GPT（Codex）完成目录选型与三款概念样张，推荐 IBM Carbon，待确认。正式 HTML 未重新生成，主项目 0 文件 +0/-0。原机 main 已对齐至 `cabe18a`。
>>>>>>> e33d27adfa0fb905061636c164f79f1312748d7e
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
- 大文件约 JSON 757 KB、HTML 374 KB、PPTX 5.6 MB。当前 20 项单测全过，Chrome 57 CSV / 全量模型明细 / 5 预警 / 4 页 / 5 宽度回归通过；未做 PowerPoint 人工打开验收。用 `python` / `grep` 抽取字段，勿整篇读入。
- DSH 沙箱下 shell 写 `worklog/` 与 `LCB-NB-field-data/` 被拒；本次 HTML 构建与浏览器回归使用临时完全权限，交接文件用 `apply_patch` 落盘。
- 每次对话结束必须产出当次改动 diff → `worklog/patches/<日期>-<NN>-<slug>.patch`（规则见 `AGENTS.md`“每次对话的 diff 产出”）。
