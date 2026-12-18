# 快照数据契约与协作约定

契约版本 v1 · 更新日期 2026-12-18

本文件是本地项目与妙搭看板之间的唯一接口说明，可单独外发。
字段清单以 2026-11 快照实测结构为准；后续变更见第 7 节。

## 1. 分工

- 本地项目：只产出月度快照 JSON，不参与看板界面开发。
- 妙搭：负责看板界面与后续迭代。界面源唯一，为妙搭仓库的
  `client/src/assets/report-template.html`；本地原有 HTML 视为历史归档。
- 本地需要同款界面时，从妙搭取最新模板。

## 2. 快照结构

顶层四个键：`meta` / `series` / `drilldown` / `plant_geo`。
数值字段可能为 `null`（无目标、无数据、月份未发生）。

### 2.1 meta

| 字段 | 类型 | 必填 | 说明 | 示例 |
| --- | --- | --- | --- | --- |
| `report_month` | string | 是 | 报告月份，`YYYYMM` | `"202611"` |
| `fixed_months` | object | 是 | 指标定格月，6 个键：`ifir_prc` / `ifir_row` / `ifir_mix` / `ra_prc` / `ra_row` / `ra_mix`，值为 `YYYY-MM` | `{"ifir_prc":"2026-07","ifir_row":"2026-06","ifir_mix":"2026-06","ra_prc":"2026-09","ra_row":"2026-09","ra_mix":"2026-09"}` |
| `schema_version` | string | 否 | 契约版本，缺省视为 `"1"`（见第 4 节） | `"1"` |

### 2.2 series

对象，键为维度组合，当前 62 条。

- 两段键 `技术|指标`：仅汇总行 `MIX|IFIR`、`MIX|RA`。
- 四段键 `技术|指标|业务分区|区域`：
  - 技术：`LCD` / `LTPS` / `a-Si` / `Oxide` / `IJP OLED`（汇总行用 `MIX`）
  - 指标：`IFIR` / `RA`
  - 业务分区：`CONSUMER` / `COMMERCIAL` / `SMB`
  - 区域：`PRC` / `ROW`

每条记录的字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `metric` | string | `IFIR` / `RA` |
| `months` | string[12] | `Jan` … `Dec` |
| `target` | number \| null | 目标 DPPM；无目标为 `null` |
| `y24` | object | `{ dppm: (number\|null)[12] }` |
| `y25` | object | 含 `vol` / `claim` / `dppm` 三个数组，各 12 项 |
| `y26` | object | 同 `y25`；未发生月份为 `null` |
| `kpi` | object | 见下表 |

`kpi` 字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `fixed_vol` | number \| null | 定格月出货量 |
| `fixed_claim` | number \| null | 定格月客诉数 |
| `fixed_dppm` | number \| null | 定格月 DPPM |
| `ytd_dppm` | number \| null | 年度累计 DPPM |
| `y25_same_dppm` | number \| null | 去年同期 DPPM |
| `yty_pct` | number \| null | 同比变化率 |
| `status` | string | `PASS` / `FAIL` / `NO_DATA` / `NO_TARGET` |

### 2.3 drilldown

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `top_offenders` | object | 键与四段 `series` 键一致（当前 60 个）；值为数组，可为空数组（当前 39 个非空） |
| `ifir_pn` | array | IFIR 机种明细，当前 157 条 |
| `ra_pn` | array | RA 机种明细，当前 279 条，结构同 `ifir_pn` |

`top_offenders` 元素字段：
`pn` / `part_desc` / `model` / `csot_model`（string）、`claim` / `denom` / `dppm`（number）。

`ifir_pn` / `ra_pn` 元素字段：

| 字段 | 类型 |
| --- | --- |
| `metric` / `tech` / `segment` / `geo2` / `pn` / `csot_model` / `part_desc` / `top_model` / `top_series` / `top_plant` | string |
| `claim` / `denom` / `dppm` / `target` / `overclaim` | number |
| `exceeds_target` | boolean |

### 2.4 plant_geo

六个键，均为数组：`ifir_plant` / `ifir_geo` / `ifir_region` /
`ra_plant` / `ra_geo` / `ra_region`。
元素字段：`name`（string）、`claim` / `denom` / `dppm` / `pns`（number）。

## 3. 校验与入库

- 服务端只校验三项：`meta.report_month` 为 `YYYYMM`；`series` 为非空对象；
  序列化后不超过 900KB。其余字段由本契约约束，服务端不校验。
- 同月重传 = 整体替换（按 `report_month` upsert）。
- 入库为手动，页面不提供入口：
  - `POST /api/snapshots`（需登录态），请求体 `{ payload, fileName? }`；
  - 或按妙搭数据库导入命令写入表 `monthly_snapshot`。
- 归档后，页面顶部时间轴出现该月份，报告按该月 `payload` 渲染。

## 4. 版本

- `meta.schema_version` 为字符串；2026-11 现有快照没有该字段，缺省按 `"1"` 处理。
- 本地新增字段或改变字段语义时递增版本号，并在交付说明里写明变更内容。
- 服务端不校验该字段；界面按版本决定是否展示新模块。

## 5. 界面容错规则

- 界面读取任何字段都必须容错：字段缺失或为 `null` 时显示「暂无数据」，
  不得抛错、不得白屏。
- 历史月份必须照常可看：新增字段只对新快照生效，老月份没有该字段时走空态。
- 妙搭现有模板中存在直接下标访问（`series[key].kpi.status`、
  `drill.top_offenders[key][0]`），新增字段时不得沿用这种写法。

## 6. 需求超出数据范围时的反馈单

当开发需求需要的数据不在快照里时，妙搭按固定三段回复：

1. 界面要改成什么。
2. 需要新增或修改的数据字段：字段路径、类型、示例值、用在哪个界面元素。
3. 相关界面 HTML 源码：文件、行号区间与片段；默认给片段，需要整份时再给整份。

字段需求示例：

- 路径：`series["LCD|IFIR|CONSUMER|PRC"].y26.vol`
- 类型：`(number|null)[12]`
- 用途：多维趋势分析页的分区 volume 图
- 示例：`[473203, 418162, 626748, null, ...]`

## 7. 变更与同步

- 本文件即交付物：复制到本地项目的 `docs/` 即可；也可以用妙搭的源码导出能力
  导出源码包后取本文件，或直接读取单个文件。
- 契约变更时递增文首版本号并更新日期；本地按版本号判断是否需要重新同步。
