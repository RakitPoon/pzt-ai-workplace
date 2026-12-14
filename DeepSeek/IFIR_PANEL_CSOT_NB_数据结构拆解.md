# IFIR_PANEL_CSOT_NB_202401-202612 数据结构拆解

- 源文件：`C:\Users\admin\Desktop\Pzt工作\市场数据\IFIR_PANEL_CSOT_NB_202401-202612_20261213_235703.csv`
- 文件时间戳：2026-12-13 23:57:03（来自文件名，表中没有单独的导出日期列）
- 拆分对象：106,580 行 × 28 列，24.8 MB，UTF-8 with BOM，逗号分隔
- 分析方式：只读；保留原始文件不动
- 建议读取方式：`pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False, na_values=[])`（原因见第 7 节 "NA")

## 0. 结论速览

1. 这是一张 **NB（笔记本）业务下 CSOT 面板的月度事实长表**：时间 × 品牌/系列/机型/料号 × 工厂 × 地理，附带 3 个基础输入字段（Claim#、Volume、Target）和 3 个派生字段（IFIR、Inclaim#、Overclaim#）。
2. **文件已经是被筛选过的单一切片**：`PRODUCT_LINE=NB`、`COMMODITY=PANEL`、`VENDOR=CSOT`、`MARK=Fixed`、`LEVEL=OTHERS`、`Month_Filter_Mode=data`、`Applied_Offset=0`。这些列全部只有一个值，制图时可直接删除。
3. 实际数据只有 **2024-01 到 2026-07**，共 31 个月；其中 **2026-07 只有 246 行且只有 PRC，没有 ROW**。而 `Original_Month_Range` / `Adjusted_Month_Range` 写的是 `2024-01 to 2026-12`，即 2026-08～2026-12 没有任何记录。
4. 列名里的 `#` 是字段名的一部分（如 `Claim#`），不是注释；用 Python 访问时要写成 `df["Claim#"]`。
5. 从数值关系可以精确反推出以下口径（建议再与数据源确认业务定义）：

```text
IFIR        = Claim# × 1,000,000 ÷ Volume          （保留 4 位小数）
Inclaim#    = Volume × Target ÷ 1,000,000          （目标率下的理论索赔量）
Overclaim#  = Claim# − Inclaim#                    （负值表示低于目标）
```

6. 数据里没有真正的空值，但 **`GEO` / `REGION` 中的 `NA` 是 North America（北美）**。用 pandas 默认参数读取会把 `NA` 当成缺失值，连带造成 7,504 行误判为空，必须用 `keep_default_na=False`。
7. 主要待决策的数据质量问题：
   - 2026-07 部分月份、2026-08～12 缺失月份如何处理；
   - 211 行 `Volume=0` 但 `Claim#>0`（合计 382 件索赔）的派生指标被写成了 0；
   - 1 行 `Target=0`（疑似漏填目标值）；
   - `Target` 不是 PN 级常量，而是随 月×系列×GEO2 变化的比率，不能直接求和或做简单平均。

## 1. 文件基本信息

| 项目 | 值 |
|---|---|
| 行数 | 106,580 |
| 列数 | 28 |
| 文件大小 | 24.8 MB |
| 编码 | UTF-8 with BOM（`utf-8-sig`） |
| 分隔符 | 逗号 |
| 时间字段格式 | `Mmm-YY`，如 `Jan-24`、`Mar-26`、`Jul-26` |
| 实际月份数 | 31 个 |
| 实际时间范围 | 2024-01 ～ 2026-07 |
| 完整月份 | 2024-01 ～ 2026-06（30 个月） |
| 最后一个月份 | 2026-07，仅 246 行、仅 PRC |
| 数据切片 | NB / PANEL / CSOT / Fixed |
| 唯一 PN | 209 |
| 唯一机型 | 529 |
| 唯一工厂 | 21 |
| 唯一地理区 | GEO 7 个、REGION 19 个 |

## 2. 数据形态与行粒度

### 2.1 一行代表什么

这是被拍平的**月度事实表**。以下字段组合可以唯一定位一行：

```text
DELIVERY_MONTH × BRAND × PLANT × MODEL × PN × GEO2 × GEO × REGION
```

- 在 106,580 行中，上述组合 0 重复。
- 其他产品属性（`BU`、`SEGMENT2`、`DIVISION`、`SERIES`、`Part_Desc`）和地理属性可以理解为随该组合一起带出的描述字段。
- 一行通常代表某个交付月中，某工厂为某个品牌/机型/料号/地理区生产的数量以及对应的索赔情况；大量组合是 `Volume=0`、`Claim#=0`，所以这是一张**保留了稀疏组合的事实表**，不是只含非零业务发生额的表。

### 2.2 一个必须注意的粒度坑

有 **18 组（36 行）**记录满足"月份、工厂、机型、PN、GEO2、GEO、REGION 完全相同"，但 `BRAND` 不同：

- 全部是 `PCG THINK NOTEBOOK` 与 `PCG WORKSTATION-NOTEBOOK` 的配对；
- 涉及的机型是 `X1 EXTREME GEN5`；
- 两组行通常有不同的 `Volume` / `Claim#`，不是完全重复行，不应直接删掉其中一组；
- 但如果把 `BRAND` 从粒度中去掉，就会被误认为重复键，汇总时也可能存在双品牌归因/重复计数的问题。

因此：**计算"总市场"时不要随意去掉 BRAND；如果只看某个品牌，请先明确该切片的品牌口径。**

### 2.3 度量字段是否可以相加

| 字段 | 是否可直接相加 | 汇总口径 |
|---|---|---|
| `Volume` | 是 | SUM |
| `Claim#` | 是 | SUM |
| `Inclaim#` | 是 | SUM；这是按目标率折算的理论索赔量 |
| `Overclaim#` | 是，但有 211 行例外 | SUM；先处理 `Volume=0 & Claim#>0` 的异常行 |
| `IFIR` | 否 | 必须用 `SUM(Claim#) × 1,000,000 ÷ SUM(Volume)` 重算，不能对行值求平均 |
| `Target` | 否 | 不是件数，而是 PPM 目标率；整体目标率 = `SUM(Volume × Target) ÷ SUM(Volume)`，或等价地 `SUM(Inclaim#) × 1,000,000 ÷ SUM(Volume)` |

## 3. 字段分组与字典

完整字段字典另见配套文件 `IFIR_PANEL_CSOT_NB_列字典.csv`。核心分组如下。

### 3.1 常量 / 元数据列（9 列，制图时可删除）

| 字段 | 唯一值 | 说明 |
|---|---:|---|
| `MARK` | 1 | 全部为 `Fixed` |
| `PRODUCT_LINE` | 1 | 全部为 `NB` |
| `LEVEL` | 1 | 全部为 `OTHERS` |
| `COMMODITY` | 1 | 全部为 `PANEL` |
| `VENDOR` | 1 | 全部为 `CSOT` |
| `Month_Filter_Mode` | 1 | 全部为 `data` |
| `Applied_Offset` | 1 | 全部为 `0` |
| `Original_Month_Range` | 1 | 全部为 `2024-01 to 2026-12` |
| `Adjusted_Month_Range` | 1 | 全部为 `2024-01 to 2026-12` |

这些列说明文件已经预设好筛选范围和月份偏移；后续不要再重复应用偏移。月份范围与实际覆盖不一致，见第 6 节。

### 3.2 维度列

| 字段 | 唯一值数 | 取值 / 示例 | 说明 |
|---|---:|---|---|
| `DELIVERY_MONTH` | 31 | `Jan-24` … `Jul-26` | 时间维度；文本月份，需要解析 |
| `BRAND` | 5 | `PCG THINK NOTEBOOK`、`PCG LENOVO NOTEBOOK`、`PCG WORKSTATION-NOTEBOOK`、`PCG LENOVO TABLET WIN`、`LENOVO-CHROME` | 行数最多的是 THINK 55,110 行、LENOVO NOTEBOOK 38,511 行 |
| `PLANT` | 21 | `LCFC`、`WISTRON-CQ`、`COMPAL-KS`、`LSSC`、`HUAQIN-NC` 等 | 前 5 大工厂合计约占 95% 的行数 |
| `BU` | 4 | `COMMERCIAL NB`、`CONSUMER NB`、`SMB NB`、`CHROMEBOOK` | 与 `SEGMENT2` / `DIVISION` 非完全一一对应 |
| `SEGMENT2` | 3 | `COMMERCIAL`、`CONSUMER`、`SMB` | CHROMEBOOK BU 分布在 COMMERCIAL 和 CONSUMER |
| `DIVISION` | 4 | `LE NB OTH`、`CON NB OTH`、`SMB NB OTH`、`CHROMEBOOK` | 基本对应 BU，存在 1 行分类例外 |
| `SERIES` | 29 | `TP T SERIES`、`IP Y SERIES`、`TP P SERIES` 等 | 5 个系列跨多个品牌 |
| `MODEL` | 529 | `T14S GEN5`、`P16 GEN2`、`X13 GEN5` 等 | 1 个机型可对应多个 PN；X1 EXTREME GEN5 跨 2 个品牌 |
| `PN` | 209 | `SD10Z34928`、`SD11M38916` 等 | 可跨机型复用；平均每个 PN 出现在 4.5 个机型中，最多 35 个 |
| `Part_Desc` | 207 | `DISPLAY CSO MNG007JA1-2 13.3 WUX` 等 | 与 PN 几乎 1:1；6,067 行含连续两个空格 |
| `GEO2` | 2 | `PRC`、`ROW` | PRC 7,355 行；ROW 99,225 行 |
| `GEO` | 7 | `AP`、`BRAZIL`、`EUROPE`、`LAS`、`META`、`NA`、`PRC` | `NA` = North America，不是缺失值 |
| `REGION` | 19 | `WE-SOUTH`、`SEA`、`JAPAN`、`INDIA`、`NA` 等 | 层级：REGION → GEO → GEO2 |

### 3.3 度量列

| 字段 | 类型 | 唯一值数 | 取值范围 | 口径 / 备注 |
|---|---|---:|---|---|
| `Claim#` | 整数 | 33 | 0 ～ 74 | 实际索赔件数；96.0% 的行是 0，均值 0.0819 |
| `Volume` | 整数 | 2,784 | 0 ～ 80,464 | 出货/生产数量；45.3% 的行是 0，总计 13,278,376 |
| `IFIR` | 浮点 | 2,285 | 0 ～ 2,000,000 | 实际每百万台索赔率；保留 4 位小数；Volume=0 时被写成 0 |
| `Target` | 浮点 | 8 | 0、173、500、730、800、1277、1408.44、1700 | 目标索赔率（PPM，按公式反推）；在 月×系列×GEO2 上唯一；1 行为 0 |
| `Inclaim#` | 浮点 | 6,369 | 0 ～ 107.8735 | 目标率下的理论索赔量 = Volume × Target / 1,000,000 |
| `Overclaim#` | 浮点 | 7,924 | -54.4324 ～ 37.1313 | 实际索赔 − 理论索赔；负值表示低于目标 |

补充：

- `Target` 的 8 个值分布：0（1 行）、173（792 行）、500（20,025 行）、730（43,497 行）、800（34,910 行）、1277（1,765 行）、1408.44（2,563 行）、1700（3,027 行）。
- `Target` 按 GEO2 有不同档位：
  - PRC：1277、1408.44、1700；
  - ROW：173、500、730、800（外加 1 行 0）。
- `Target` 当前实际挂在 **月份 × 系列 × GEO2** 层级；在 月×机型×GEO2 上也唯一。同一个月同一个 PN 可能出现在多个系列/机型中，因此同一个 PN 会出现多个不同 Target，这不是脏数据，而是目标值粒度不同。

## 4. 度量口径验证

用整个文件逐行验证，结果如下（这是根据数据反推的口径，非官方字段说明）：

| 校验项 | 结果 |
|---|---|
| `Inclaim# = Volume × Target / 1,000,000` | 106,580 行全部成立（最大浮点误差 1.78e-15） |
| `IFIR = Claim# × 1,000,000 / Volume` | Volume>0 的 58,311 行全部成立；差异来自 `IFIR` 保留 4 位小数 |
| `Overclaim# = Claim# − Inclaim#` | 106,369 行成立；另外 211 行例外 |
| `Overclaim#` 例外 | 这 211 行全部是 `Volume=0 & Claim#>0`，其 `Inclaim#=0`、`Overclaim#=0`、`IFIR=0` |
| `Claim# = Inclaim# + Overclaim#` | 106,369 行成立；211 行不成立 |
| 负数 / 负 Volume / 负 Claim# | 无 |
| 原始空字符串 | 无（以 `keep_default_na=False` 读取后，28 列均无空字符串） |

全局合计（用于对账）：

| 指标 | 合计 / 结果 |
|---|---:|
| Volume | 13,278,376 |
| Claim# | 8,727 |
| Inclaim# | 13,394.54 |
| Overclaim# | -5,049.54 |
| Inclaim# + Overclaim# | 8,345 |
| 差额（Claim# − (Inclaim#+Overclaim#)） | **382**（正好等于 211 行零 Volume 记录的索赔合计） |
| 整体 IFIR | 657.23 PPM（8727 × 1e6 ÷ 13278376） |
| 按 Volume 加权的 Target | 1,008.75 PPM |

注意：整体实际索赔率 657.23 PPM 的分母没有把零 Volume 行计入，但分子包含了那 382 件索赔；如果为了和行级 `IFIR` 的定义一致而排除这些零 Volume 索赔，整体 IFIR 会变为 628.47 PPM（8345 × 1e6 ÷ 13278376）。制图前需要决定采用哪一种口径。

## 5. 维度层级关系

### 5.1 产品层级

- `SERIES → MODEL`：一个系列对应多个机型；一个机型只属于一个系列。
- `MODEL ↔ PN`：多对多。209 个 PN 与 529 个机型交叉使用；每个 PN 平均 4.5 个机型，每个机型 1～6 个 PN。
- `PN ↔ Part_Desc`：几乎 1:1；有 2 个 `Part_Desc` 各对应 2 个 PN：
  - `DISPLAY CSO MNG007DA8-1 16.0 WQX` ← `SD11Q44714`、`5D11Q44709`
  - `DISPLAY FRU MNG007DA2-3 16WQX ColorCSO` ← `5D11L40981`、`5D11L55822`
- `BRAND` 与 `SERIES` / `MODEL` 不是严格的父子关系：
  - 5 个 SERIES 跨品牌（`IP CONS CB SERIES`、`IP Y SERIES`、`TB K SERIES`、`TP P SERIES`、`TP T SERIES`）；
  - `X1 EXTREME GEN5` 同时出现在 THINK 和 WORKSTATION 两个 BRAND 下（即前文 18 组记录）。
- `BU` 与 `SEGMENT2` / `DIVISION`：
  - `BU=CHROMEBOOK` 的行分属 `COMMERCIAL` 和 `CONSUMER` 两个 SEGMENT2；
  - 有 1 行 `BU=SMB NB` 却归入 `DIVISION=CHROMEBOOK`；
  - 其余 BU 基本对应固定的 SEGMENT2 和 DIVISION。

建议：做图表时不要把 `BRAND / SERIES / MODEL` 当成一棵严格树，也不要把 `BU / SEGMENT2 / DIVISION` 随便互换。先确定一个业务分组口径，再在其上汇总。

### 5.2 地理层级

`GEO2 → GEO → REGION` 是干净的层级关系：

- PRC（GEO2）→ PRC（GEO）→ PRC（REGION），共 7,355 行；
- ROW（GEO2）→ AP / BRAZIL / EUROPE / LAS / META / NA，共 99,225 行；
- 每个 REGION 只属于一个 GEO；每个 GEO 只属于一个 GEO2。

### 5.3 工厂与产品

- 21 个工厂；同一工厂会生产多个品牌/机型/PN，同一 PN 也可能在多个工厂生产。
- 工厂不是 PN 的唯一属性，而是独立维度；如果看"某面板的品质表现"，需要先用 Volume 或 Claim 加权汇总多个工厂。

## 6. 时间覆盖

| 项目 | 情况 |
|---|---|
| 实际月份 | 2024-01 ～ 2026-07，共 31 个 |
| 完整月份 | 2024-01 ～ 2026-06（30 个月） |
| 2026-07 | 246 行、53 个 PN、154 个机型；只有 PRC（246 行），没有 ROW |
| 月行数范围 | 246（2026-07）～ 4,745（2026-06）；完整月份的月行数中位数约 3,312 |
| 2026-08 ～ 2026-12 | 完全无记录；但两个月份范围元数据列都写 `2024-01 to 2026-12` |
| 文件名 | 也写 `202401-202612`，比实际多出 5 个月 |

由于月份是 `Mmm-YY` 文本，不能直接按字符串排序（`Apr-24` 字典序会排在 `Jan-24` 前面）。清洗时应转换成日期，例如：

```python
df["month"] = pd.to_datetime(df["DELIVERY_MONTH"], format="%b-%y")
```

建议把 2026-07 标成未完整月，在做月度趋势或同比/环比时先排除，或单独标注；2026-08～12 需要确认是尚未产生数据、被截断，还是导出问题。

## 7. 数据质量清单

### 7.1 必须先处理的点

1. **`NA` 被误读为缺失值（7,504 行）**
   - `GEO='NA'`、`REGION='NA'` 都是 North America，不是空值。
   - 用默认 `pd.read_csv` 读取时，`GEO` 和 `REGION` 都会正好少 7,504 行；这会导致 ROW 的地理分析凭空丢掉北美。
   - 解决：读取时加 `keep_default_na=False, na_values=[]`（或显式指定 `na_values` 不包含 `NA`）。

2. **时间范围与元数据不一致 + 2026-07 残缺**
   - 文件元数据与实际数据差 5 个月；
   - 2026-07 只有 PRC 且行数只有正常月份的约 5%～10%。

3. **Volume=0 但 Claim#>0 的 211 行、382 件索赔**
   - 这些行 `Inclaim#=0`、`Overclaim#=0`、`IFIR=0`；
   - 导致全局 `Inclaim#+Overclaim#=8,345`，比 `Claim#=8,727` 少 382；
   - 也导致 `IFIR` 在分母为 0 时被写成了一个有误导性的 0；
   - 需要确认是"有索赔但 Volume 未匹配到"还是数据导出规则。常见处理：保留 `Claim#` 原始值，`IFIR` 按 Volume=0 设为缺失值，并把是否纳入索赔率分母作为明确口径。

4. **1 行 Target=0**
   - 2026-06、LENOVO-CHROME、`CB 15M8910`、PN `SD11S95558`，Volume=31、Claim#=0；
   - 很可能是目标值漏填，建议标记为缺失或单独说明，不要当作有效的"零目标"参与目标率计算。

### 7.2 制图与汇总口径相关

5. **`Target` 是比率，不是可加度量**
   - 同一 PN 因跨机型/跨系列会出现多个 Target；
   - 不要对 Target 直接 `mean()` 或 `sum()`；
   - 整体目标率用 Volume 加权，或用 `SUM(Inclaim#)` 反推。

6. **`IFIR` 不能对行值做平均**
   - 行级 IFIR 在 Volume 小时会有极大值（最大 2,000,000，例如 Volume=1、Claim=2）；
   - 正确的汇总方式是先合并 Volume 和 Claim# 再重算比率；
   - 行级 IFIR 适合做明细/散点/异常点分析，不适合直接平均。

7. **BRAND 粒度冲突（18 组 / 36 行）**
   - 同一个月、工厂、机型、PN、地理区在 THINK 和 WORKSTATION 两个品牌下各有一条；
   - 汇总品牌时必须保留 BRAND；汇总全公司时需确认这些是否会被重复计算。

8. **产品维度非严格层级**
   - 5 个 SERIES 跨品牌、X1 EXTREME GEN5 跨品牌；
   - CHROMEBOOK 的 BU/SEGMENT2/DIVISION 分类存在例外；
   - 做品牌/系列/细分市场交叉表前，建议先固定分组映射。

9. **文本标准化**
   - `Part_Desc` 有 6,067 行包含连续两个空格（如 `DISPLAY CSO  MNG007DA2-3 16.0 WQX`）；
   - 展示标签前建议用 `str.strip()` + `str.replace(r"\s+", " ", regex=True)` 统一；
   - 两个 `Part_Desc` 各对应两个 PN，按描述合并时要接受这一事实。

10. **零值与长尾**
    - `Volume=0` 占 45.3%（48,269 行）；
    - `Claim#=0` 占 96.0%（102,323 行）；
    - `Volume` 最大 80,464（2026-03、LENOVO-CHROME、`100E CB G5 M89`、PN `SD11Q26880`、NA 区）；
    - 因而行级均值/行级比率波动会很大，月度趋势和分类对比最好基于聚合后的分子/分母；必要时考虑对数坐标或截尾展示，但原始值应保留。

### 7.3 较小的点

11. `DELIVERY_MONTH` 是英文月份缩写文本，需处理日期解析和排序。
12. 文件没有单独的"快照版本"列，只有文件名中的导出时间；如果以后追加多个导出文件，建议增加 `snapshot_date` / `source_file`。
13. 28 列在原始层面没有空字符串；`Volume`、`Claim#` 没有负数，也没有完全重复的行（按包含 BRAND 的业务键判断）。

## 8. 后续清洗/制图建议

建议的清洗顺序：

1. **读取**：`utf-8-sig` + `keep_default_na=False`，保留 `NA` 为 North America。
2. **列处理**：删除 9 个常量/元数据列（`MARK`、`PRODUCT_LINE`、`LEVEL`、`COMMODITY`、`VENDOR`、`Month_Filter_Mode`、`Applied_Offset`、`Original_Month_Range`、`Adjusted_Month_Range`），或至少不放入图表维度；可从文件名补一个 `snapshot_date`。
3. **文本规范化**：对 `Part_Desc` 等文本去首尾空格、合并连续空格；保留 `BRAND` 与 `MODEL` 的现有区分。
4. **日期解析**：月份转成 `datetime`；增加 `year`、`quarter`、`year_month`。
5. **月份标记**：把 2026-07 标记为不完整月份；决定月度图表是否只到 2026-06，或对 ROW 展示到 2026-06、对 PRC 单独展示到 2026-07。
6. **异常行标记**：为 `Volume=0 & Claim#>0`、`Target=0` 增加标志列，而不是直接删掉，方便审计。
7. **派生指标**：
   - 保留原始 `Claim#`、`Volume`、`Target`；
   - 重新计算 `IFIR`（Volume=0 → 缺失），不要把占位 0 当成真实值；
   - 重新计算 `Overclaim# = Claim# - Inclaim#`（或明确是否沿用源表的"Volume=0 时为 0"的规则）；
   - 所有比率均以聚合后的分子/分母重新计算。
8. **聚合维度**：
   - 月度：`month`；
   - 业务：`BRAND`、`BU`、`SEGMENT2`、`DIVISION`、`SERIES`（注意层级例外）；
   - 产品：`MODEL`、`PN`、`Part_Desc`；
   - 制造：`PLANT`；
   - 地理：`GEO2`、`GEO`、`REGION`。
9. **建议图表**：
   - 月度趋势：`SUM(Volume)`、`SUM(Claim#)`、`IFIR = SUM(Claim#)×1e6/SUM(Volume)`；
   - 目标对比：实际索赔率 vs Volume 加权 Target，或 `SUM(Overclaim#)`（确认零 Volume 口径后）；
   - 品牌/细分市场/工厂/区域的条形图或堆叠图；
   - Top N 机型/PN 的 Volume、Claim#、IFIR；
   - 行级 IFIR 只用于散点、异常点识别，不用于均值趋势。

## 9. 需要你确认的三点

1. **时间口径**：2026-07 的 PRC 数据是否属于不完整月？2026-08～12 是尚未产生、被截断，还是导出范围设置问题？默认建议：月度趋势用 2024-01～2026-06；如果保留 2026-07，则单独标注。
2. **零 Volume 索赔**：211 行 / 382 件索赔是保留并单独统计，还是从索赔率计算中剔除？默认建议：保留 `Claim#` 原始记录，但 `IFIR` 在 Volume=0 时设为缺失，不纳入比率分母，同时在质量日志中记录。
3. **字段业务定义**：上述 `Target` / `IFIR` / `Inclaim#` / `Overclaim#` 的业务含义是否与源系统一致？（目前是根据全量数值关系反推得出。）

---

配套文件：`IFIR_PANEL_CSOT_NB_列字典.csv`（28 个字段的字典，UTF-8 BOM，Excel 可直接打开）。
