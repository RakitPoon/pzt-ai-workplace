# LCB-NB-field-data 数据口径与契约规范（SPEC）

本文件固化项目的数据清洗规则、指标口径、`CSOT` 面板技术分类逻辑以及统一中间数据 `JSON`（JavaScript Object Notation）结构，供当前工程及跨对话/多模型协作共同遵循。

---

## 1. 核心指标与时间口径

| 指标 | 全称与含义 | 公式 | 固定月偏移（相对报告月 `YYYYMM`） | 年度月份序列（12 列） |
| :--- | :--- | :--- | :--- | :--- |
| `IFIR` | Initial Field Incident Rate（早期市场不良率） | `SUM(Claim#) / SUM(Volume) * 1,000,000`（`DPPM`） | `PRC`：`-4` 个月；`ROW`：`-5` 个月 | 自然年 `Jan` ~ `Dec` |
| `RA` | Return/Repair Activity（市场返修率） | `SUM(Claim#) / SUM(MM) * 1,000,000`（`DPPM`） | `PRC` 与 `ROW` 均为 `-2` 个月 | 财年 `Apr` ~ `Mar`（`Y26` 对应 `2026-04` ~ `2027-03`） |

- **`YTD`（Year-to-Date，年度累计）**：当年已定稿月份（Fixed Months）的 `SUM(Claim#) / SUM(Volume 或 MM) * 1,000,000`。
- **`YTY`（Year-to-Year，同比改善率）**：**严格同期对比**，取与 `Y26` 相同已定稿月份区间的 `Y25` 累计 `DPPM`：
  - `YTY_pct = (Y25_same_period_DPPM - Y26_YTD_DPPM) / Y25_same_period_DPPM`
  - 正值表示改善（`↓XX%`），负值表示恶化（`↑XX%`）。内外部均采用方案 A。IFIR 从 1 月、RA 从 4 月起，截止到相应地区或 MIX 定稿月。同期基数缺失、索赔数缺失或基准 DPPM 为零时不计算同比，明确记录的零索赔仍为零。
- **达标判断**：
  - 有数据且有目标时，固定月 DPPM 不高于目标为达标。IJP OLED 单列，未给定目标，`target = null`。存在实绩时显示 `NO_TARGET`，无实绩时显示 `NO_DATA`。
- **`MIX IFIR` 关账月份**：取 `min(PRC fixed month, ROW fixed month)`，即最新 `ROW` 固定月（2026-11 报告对应 `2026-06`），保证 `PRC + ROW` 同月加总完整。

---

## 2. 业务单元（`BU`）与面板技术（`Tech`）分类规则

1. **业务范围过滤**：
   - `NB` 正式统计仅包含 `BU` ∈ `{CONSUMER NB, COMMERCIAL NB, SMB NB}`。
   - `BU == CHROMEBOOK` 严格排除在 `LCD` 与分技术汇报指标之外，单独汇总保存在内部快照的 `quality_guard.chromebook_summary`。
   - 缩写对应：`LBG = Consumer`，`TBG = Commercial`，`SMB = SMB`。

2. **`CSOT` 面板型号技术识别规则**（配置在 `config/rules.yaml`，优先级从高到低）：
   1. `model_overrides[PN]` 补充已确认的完整型号，保留原始描述。技术特例 `pn_overrides[PN]` 优先于编码规则。本期和历史共用识别逻辑。
      - 2026-12-17 确认 `5T51U36693` 和 `5D10S40168` 为贴合产品，按料号精确标为 `TOUCH`。即使描述中出现 LCD、CSO、CSOT 或面板型号，仍按此特例处理。
      - 同时将描述为 Touch 的 FRU 备件（排除 `NON-TOUCH`）以及含独立 `Lab` / `Laibao` / `LB` / `LBO` / `莱宝` 标识的料号标为 `TOUCH`；避免把 `LABEL` 等词误判为莱宝。
      - `TOUCH` 与 `PENDING` 均不属于面板技术。IFIR 同时排除索赔和出货量，RA 同时排除索赔和 MM；LTPS、LCD、MIX、累计、同比及面板明细均沿用该范围。报告月排除量记于 `quality_guard.market_exclusions`，历史源行保留并记于 `quality_guard.history_exclusions`。
   2. **喷墨 OLED**。标准型号第 8 位（第二个字母）为 `Z` 时归入 `IJP OLED`，优先于通用 OLED 关键词。`SD11V24541` 的型号 `MNG001DZ1-1` 第 7 位为 `D`（WQXGA），第 8 位为 `Z`（IJP OLED）。
   3. **OLED**。其余 WP 前缀或描述含 OLED 的面板归入 `OLED`，例如 `WPE009Z21-1`。
   4. **其余标准型号**。按第 8 位判定技术。
      - `X` → `Oxide`（金属氧化物，如 `MNE007DX1-1`、`MNF601BX1-1`、`MNE007QX2-2`）
      - `S` / `T` → `a-Si`（非晶硅，如 `MNE007QS3-3`、`MNG007QT1-2`、`MNF601BS1-1`）
      - `A` / `B` → `LTPS`（低温多晶硅，如 `MNG007DA6-2`、`MNE007JA1-3`、`MNF601BA1-4`、`MNE007QB1-1`、`PN8807DB1-1`）
   5. 无型号料号：以 `5` 开头且未匹配到标准 CSOT 型号、描述中也无明确 `LTPS` / `OLED` / `a-Si` / `Oxide` 技术标识的，归 `PENDING`，不进入旧料号 LTPS 兜底；其余明确包含 `CSOT` 或 `CSO` 的旧料号暂按 `LTPS` 统计，型号留空；其他未识别项（例如 `5D11F52371` 的 HKC 备件）列为 `UNCLASSIFIED`。`PENDING`、`TOUCH`、`UNCLASSIFIED` 均不计入正式技术与 LCD 汇总。

3. **面板分辨率与分组**（第 7 位，Q1 与 Q2 为暂行规则）
   1. **标准 `MN`/`PN`/`WP` 编码 `字母1` 映射**（匹配正则 `(?:MN|PN|WP)[A-Z0-9]{4}([A-Z])[A-Z0-9]\d`）：
      - `L` → `HD`（High Definition，1366×768）
      - `B` → `FHD`（Full High Definition，1920×1080）
      - `C` → `WQHD`（Wide Quad High Definition，2560×1440）
      - `E` → `UHD`（Ultra High Definition，3840×2160）
      - `Q` / `J` → 暂统一为 `WUXGA`（1920×1200）
      - `D` → `WQXGA`（Wide Quad Extended Graphics Array，2560×1600；兼容 `WQX`/`WQXI`/`2.5K`/`QHDI`）
      - `H` / `Z` → 暂归超高分辨率（>2.8K）或特殊定制高分辨率，`Resolution_Group` 为 `Custom/High-Res`。具体 `Resolution` 按描述细分，缺失时保留组名。明示 2.8K 的记录仍显示 2.8K。其他型号的分组与具体分辨率一致。
   2. **`Part_Desc` 关键词兜底与 H/Z 类细分**（最长优先顺序）：`WQUXGA/WQUX` → `WQXGA+/WQX+` → `3.2K` → `3K` → `2.8K` → `WQXGA/WQXI/WQX/2.5K` → `WQHD/QHDI/QHD` → `WUXGA/WUX` → `UHDI/UHD` → `FHD` → `2K` → `HD`。

4. **`LCD` 汇总口径**：
   - `LCD = LTPS + a-Si + Oxide`（排除 `OLED`、`IJP OLED`、`CHROMEBOOK` 和 `UNCLASSIFIED`）。

---

## 业务确认记录（2026-12-16）

| 编号 | 议题 | 处理口径 | 状态 |
| --- | --- | --- | --- |
| Q1 | 分辨率 J 与 Q | 暂按相同的 WUXGA 处理 | 暂行 |
| Q2 | 分辨率 H 与 Z | 超高分辨率（>2.8K）或特殊定制高分辨率，保留明文规格 | 暂行 |
| Q3 | 技术码 Z | IJP OLED（喷墨 OLED） | 已确认 |
| Q4 | LCD 范围 | 包含 Oxide，排除 IJP OLED | 已确认 |
| Q5 | YTY | 方案 A，内外部均比同期 | 已确认 |
| Q6 | 无编码料号 | `SD10Q67046` → `MNE007JA1-1`。其余按 [Q6_model_todo.md](Q6_model_todo.md) 逐项核对 | 示例已确认，其余待查 |

---

## 3. 统一中间数据契约（`data/processed/field_data_YYYYMM.json`）

```json
{
  "meta": {
    "report_month": "202611",
    "generated_at": "ISO8601",
    "ifir_file": "...",
    "ra_file": "...",
    "ifir_rows": 4753,
    "ra_rows": 8074,
    "fixed_months": {
      "ifir_prc": "2026-07",
      "ifir_row": "2026-06",
      "ifir_mix": "2026-06",
      "ra_prc": "2026-09",
      "ra_row": "2026-09",
      "ra_mix": "2026-09"
    },
    "fixed_month_labels": { "ifir_prc": "Jul 2026", "...": "..." },
    "pn_mapping": { "csv": "config/pn_csot_mapping.csv", "csv_loaded": 162, "fallback_parsed": [] }
  },
  "targets": { "...": "..." },
  "internal_benchmark": [ { "customer": "...", "y25": 0, "y26_target": 0, "y26_est": 0, "y27_target": 0, "competitor": "...", "competitor_est": 0 } ],
  "series": {
    "MIX|IFIR": { "months": ["Jan", ...], "y24": {...}, "y25": {...}, "y26": {...}, "target": 1063, "kpi": {...} },
    "LCD|IFIR|CONSUMER|PRC": { "..." },
    "LTPS|RA|SMB|ROW": { "..." }
  },
  "summary_tables": {
    "CONSUMER": { "PRC_IFIR": {...}, "ROW_IFIR": {...}, "PRC_RA": {...}, "ROW_RA": {...} },
    "COMMERCIAL": { "..." },
    "SMB": { "..." }
  },
  "drilldown": {
    "ifir_pn": [ { "metric": "IFIR", "tech": "...", "segment": "...", "geo2": "...", "pn": "...", "pn_type": "MAIN|FRU|MECH_ASM", "csot_model": "...", "csot_family": "...", "size_inch": "...", "resolution": "...", "resolution_group": "...", "part_desc": "...", "top_model": "...", "top_series": "...", "top_plant": "...", "claim": 0, "denom": 0, "dppm": 0, "overclaim": 0, "target": 0, "exceeds_target": false } ],
    "ra_pn": [ { "metric": "RA", "...": "字段与 ifir_pn 完全一致" } ],
    "ifir_csot_model": [ { "csot_model": "...", "csot_family": "...", "resolution": "...", "resolution_group": "...", "size_inch": "...", "pn_count": 2, "pns": ["SD...", "5D..."], "main_claim": 0, "fru_claim": 0, "claim": 0, "denom": 0, "dppm": 0 } ],
    "ra_csot_model": [ { "csot_model": "...", "...": "字段与 ifir_csot_model 完全一致" } ],
    "top_offenders": { "LCD|RA|SMB|ROW": [ { "pn": "...", "part_desc": "...", "model": "...", "series": "...", "claim": 0, "denom": 0, "dppm": 0 } ] }
  },
  "plant_geo": {
    "ifir_plant": [...], "ra_plant": [...],
    "ifir_geo": [...], "ra_geo": [...],
    "ifir_region": [...], "ra_region": [...]
  },
  "quality_guard": {
    "unclassified": [...],
    "zero_denom_claims": [...],
    "chromebook_summary": [...],
    "low_volume_alerts": [...],
    "resolution_conflicts": [ { "pn": "...", "csot_model": "...", "tech": "...", "resolution": "...", "conflict": "code:D->WQXGA vs desc:WQHD", "match_source": "AUTO_CODE", "part_desc": "...", "metrics": ["RA"] } ],
    "excel_audit_diffs": [ { "key": "MIX|IFIR", "month": "2026-06", "old_vol": 786808, "new_vol": 699969, "vol_diff": -86839, "old_claim": 300, "new_claim": 299, "claim_diff": -1, "old_dppm": 381.29, "new_dppm": 427.16, "status": "CORRECTED_FROM_RAW", "previous_approval": { "vol": 698806, "claim": 297, "dppm": 425.01, "approved_on": "2026-12-16" } } ],
    "monthly_balance": [ { "metric": "IFIR", "month": "2026-06", "sources": { "PRC": "202610", "ROW": "202611" }, "old_vol": 786808, "old_claim": 300, "vol": 699969, "claim": 299, "dppm": 427.16, "tech_vol": 699969, "tech_claim": 299 } ],
    "market_exclusions": [ { "metric": "RA", "pn": "5D10S39795", "tech": "TOUCH", "part_desc": "...", "claim": 0, "denom": 0 } ],
    "history_exclusions": [ { "metric": "IFIR", "pn": "5D11F52371", "tech": "UNCLASSIFIED", "denom": 2, "claim": 2 } ]
  }
}
```

### 3.1 字段来源与聚合口径（与 `src/etl.py` 实现一致）

- **面板属性来源**：`pn_type` / `csot_model` / `csot_family` / `size_inch` / `resolution` / `resolution_group` 一律取自 `config/pn_csot_mapping.csv`（由 `src/build_pn_mapping.py` 生成，保留 `Match_Source = MANUAL` 人工行）。`etl.py` 只读该文件、不回写；若本次 rawdata 出现映射表未覆盖的料号，则按同一套规则（取该料号出现次数最多的 `Part_Desc`）即时解析，并记录在 `meta.pn_mapping.fallback_parsed`。
- **`drilldown.ifir_pn` / `ra_pn`**：仅含已分类技术（`LTPS` / `a-Si` / `Oxide` / `OLED` / `IJP OLED`），`UNCLASSIFIED` 不并入；粒度为 `tech × segment × geo2 × pn × part_desc`；口径为该 metric 的全量 NB 数据（与 `top_offenders` 一致，不限固定月）。
- **`drilldown.ifir_csot_model` / `ra_csot_model`**：在同一口径上按 `csot_model` 聚合，跨 `segment` / `geo2` 汇总。
  - 仅聚合有华星型号且技术已分类的料号。已确认的 `SD10Q67046` 按 `MNE007JA1-1` 归并。尚无型号的旧料号保留 PN 明细。
  - `claim` / `denom` 为该型号全部料号合计；`main_claim` / `fru_claim` 按 `pn_type` 拆分，`MECH_ASM` 计入 `claim` 但不计入这两项。
  - `csot_family` / `resolution` / `resolution_group` / `size_inch` 取该型号下料号中出现最多的非空值；`pns` 升序；排序为 `claim` 降序 → `denom` 降序 → `csot_model` 升序（保证重跑稳定）。
- **`quality_guard.resolution_conflicts`**：来自映射表 `Resolution_Conflict`（型号编码推导分辨率与 `Part_Desc` 明文不一致），覆盖本次 rawdata 中出现的全部料号（含 `CHROMEBOOK`），`metrics` 标注该料号出现在 `IFIR` / `RA` 哪一侧。
- **`quality_guard.market_exclusions`**：报告月 NB 数据中 `Tech` 为 `TOUCH` 或 `PENDING` 的分组排除量；`history_exclusions` 记录历史对应项。两者均不进入技术、LCD、MIX、YTD 和同比。
- **确定性排序（并列兜底）**：`top_model` / `top_plant` / `top_offenders` / `plant_geo` / `zero_denom_claims` 的 pandas 排序一律使用 `kind="stable"`，并列项固定按分组键（机型 / 系列 / 工厂 / 料号）名称升序兜底；`ifir_pn` / `ra_pn` 行序与 `low_volume_alerts` 使用 Python 稳定排序，输入顺序来自已排序的分组结果。连续多次运行产出的 JSON 除 `meta.generated_at` 外完全一致（`2026-12-16-06` 实测连续 5 次）。

### 3.2 已采纳的台账修正

- 2026-12-16 首次确认采用报告月 `202611` 的 29 项新值（IFIR 14 项、RA 15 项）。`config/approved_corrections.csv` 保存报告月、固定月、统计项、新旧分母和索赔量、采纳日期。原始模板只读。21 项一致和 6 项新增月份不在本次确认范围内。
- 本期重跑仍按原模板对账。仅当报告月、固定月、统计项及新旧数量全部匹配时，`CORRECTED_FROM_RAW` 记录带 `approved_on`。Excel 的 `Audit_Summary` 保留 A–L 列，M 列显示新值采纳日期。复核状态仅在内部快照和台账里保留。
- 以后报告月先将已采纳的历史数量写入对应年度、月份和统计项，再计算 MIX、YTD 及同比。DPPM 由确认后的索赔量和分母重算。若历史值与原值、采纳值均不一致，需复核冲突。较早报告不应用后续决定。

- 同日按用户指示，历史重算影响的 3 个 6 月 IFIR 汇总（LCD、LTPS、a-Si）采用新结果并重新待复核。保留原确认记录，26 项仍有效。待复核记录仅在 `previous_approval` 下显示上次决定，不带顶层 `approved_on`。Excel 的 `Audit_Summary` N 列可筛选待复核，K 列是新值，O–R 列是上次确认的 DPPM、分母、索赔量和日期。

### 3.3 Y26 关账月重算与平衡检查

- 月报通过 `config/rules.yaml` 中的 `history_csv` 读取仓库内按料号、描述、业务单元和地区保留的定稿数量。历史源有变时执行 `python src/build_history.py --archive ../IFIR`，正常月报直接运行 `python src/etl.py --month 202611`、`python src/build_html.py --month 202611`。不要改原始文件和模板。
- 源文件清单见 `history_sources`。202608 取两份工作簿的 Export 页（IFIR PRC 1–4 月、ROW 1–3 月，RA 4–6 月），排除未关账的 4 月 ROW。202609、202610 各取一对带时间戳的 CSV 补齐后续固定月。再按报告月载入仓库内后续的历次 CSV。只使用 Fixed、NB 和三个正式 BU，过滤 Chromebook、台式机与只有目标的空记录。缺少 SEGMENT2 的工作簿按 BU 映射。
- 仅重算有定稿明细的 Y26 区间，Y24、Y25 沿用模板。技术分类沿用本期规则，OLED 与 IJP OLED 分别统计，历史未纳入面板统计的料号（`TOUCH` / `PENDING` / `UNCLASSIFIED`）及其数量见 `quality_guard.history_exclusions`。同一统计期的 PRC、ROW 均关账后再算 MIX。每月同时核对各 BU、各地区 LCD 与三技术，以及各技术 MIX 和 LCD MIX 的数量。重复或冲突的历史分组、缺少所需历史月份、数量不平时停止发布。YTD 用累计分子、分母重算。
- `quality_guard.monthly_balance` 对应 Excel 的 `Monthly_Balance`。PRC、ROW 来源月指文件报告月，固定月为指标所属月。G、J 列分别为分母和索赔差额。L–R 列为 OLED，S–Y 列为 IJP OLED。两者都不进入 LCD 汇总。
- 零分母 DPPM 为 `null`，分母大于零且无索赔为 0。JSON 快照与看板内嵌数据均严格禁止 NaN、Infinity。回归检查用 `python -m unittest discover -s tests -v`。

### 3.4 对外离线 HTML

- `build_html.dashboard_data` 逐层选取报告月和定稿月、两组 LCD MIX 与可见技术（LTPS、a-Si、Oxide、IJP OLED）的分区序列、分区料号和 Top 5 机型、工厂与区域汇总所需字段。看板数据剔除标准 OLED 与 `WPE009Z21-1`，IJP OLED 仍独立保留；界面术语使用 fix / 失效 / volume。原始文件名、映射日志、内规竞手、`quality_guard` 及审计记录不进入 HTML。内部快照和台账仍按原契约保存。
- 超标预警仅计 `kpi.status == FAIL` 的分区，按定稿月 DPPM 减目标值降序排列。LCD 与分技术分别判断。主要影响机型及索赔数取 `top_offenders` 第一条，华星机种按同指标的 PN 关联。
- `ifir_pn` / `ra_pn` 提供机种检索明细，覆盖所有有 `csot_model` 的本期记录。只匹配到一款时，按指标和 fix 月分别用筛选后的索赔合计与分母合计计算 DPPM。IFIR 两区 fix 月不同，不跨月合并。分区明细另按 `ifir_pn` / `ra_pn` 聚合为 fix 月华星型号 × 整机机型的全部明细（含失效数为 0 的型号），列为华星型号、整机机型、分母、失效数、DPPM；没有机种级历史序列，跳转后展示所选技术、指标、业务与地区的整体趋势和当月模型失效明细。
- 多维趋势的单图、六分区和详情 CSV 导出当月全部华星机种失效明细（含零失效型号），包含报告月、技术、指标、业务、区域、fix 月、华星型号、整机机型、volume 或 MM、失效数、DPPM；机种检索 CSV 与异常归因 CSV 沿用各自筛选口径。分母为 IFIR volume 或 RA 装机台月数。缺失值留空。
