# LCB-NB-field-data

CSOT（China Star Optoelectronics Technology，华星光电）面向 Lenovo Notebook（联想笔记本电脑，`NB`）外场质量数据（`Field Data`）的自动化分析与双端交付工程。

## 换电脑查看成果

在 `pzt-ai-workplace` 的 `main` 分支执行 `git pull --ff-only`。首次使用可先运行 `git clone https://github.com/RakitPoon/pzt-ai-workplace.git`。本项目位于 `work-together/LCB-NB-field-data/`，按普通目录管理，无需初始化子模块。直接打开 [output](output/) 下的 HTML、PPTX 或 Excel 即可查看已生成的成果，无需重新运行数据处理。

`github-src/ppt-master/` 是可选的本地参考目录。[原参考项目的固定版本](https://github.com/hugohe3/ppt-master/tree/ed319aafd559e41cf7980ef70ab84ec24f68c059) 仅用于查阅，生成报表不需要下载它。

## 核心能力

用同一份月报快照生成交互看板、客户汇报和内部台账。

1. **对外交互看板（HTML）**
   - 浏览器直接打开单个文件即可离线查看。总览驾驶舱展示 MIX 实绩、分区达标数与超标预警。点击预警中的华星机种查看该型号，点击行尾箭头查看分区趋势。
   - 多维趋势分析提供六分区月度图、当月华星机种失效明细和华星机种检索。明细列出该分区 fix 月的全部华星型号（含失效数为 0 的型号），展示华星型号 / 整机机型 / volume（RA 为 MM）/ 失效数 / DPPM；支持单图、合并六分区和机种检索结果分别导出 CSV。看板不展示 OLED 分类及 WPE009Z21-1，IJP OLED 仍独立保留。界面术语为 fix / 失效 / volume。文件使用 UTF-8 BOM，保留零值，缺失值留空。
   - 输入华星机种或关联料号可模糊匹配，点击型号可精确匹配。检索涵盖有华星机种编码的本期料号，含零失效记录。单机种按指标和 fix 月分别汇总。分区趋势展示该分区整体的历史序列。
   - 另有异常归因、工厂与区域分析。对外文件仍包含料号、机种、整机型号和工厂明细。内规、竞手对标、数据质量检查及原始文件信息保留在内部数据中。
2. **客户汇报演示文稿（`PPTX`，PowerPoint Open XML Presentation）**
   - 基于原 9 页 16:9 汇报模板自动更新全部 **52 张原生可编辑图表**、第 1 页 **3 张汇总表**以及全部 9 页顶部结论文案与超标影响机种。
   - 自动将外部断链替换为独立内嵌数据包（`chartN.xlsx`），消除 PowerPoint 打开弹窗并支持直接“编辑数据”。
   - 图例中的旧年度目标系列按报告期规范为目标年（202611 为 `Y26 target`），目标值取自统一 JSON 的 `target`。
   - 第 2–7 页六宫格中，超标或 YTD YTY 上升（恶化）的 BU×地区单元，按失效数最高的机种标注“影响机种”及贡献 DPPM；贡献 = 该机种固定月失效数 ÷ 该单元固定月总数 × 1,000,000（固定月口径；历史月份无 `MODEL` 粒度）。第 8–9 页保持原超标影响机种口径。
3. **更新版历史汇总台账（`Excel`）**
   - 非破坏式基于 `present-dataframe.xlsx` 产出带月份后缀的新台账，回写最新月校验数据并附带 `Audit_Summary` 对账审计页。

## 目录结构

```text
LCB-NB-field-data/
├── rawdata/                      # 每月原始 IFIR_*.csv 与 RA_*.csv
├── config/rules.yaml             # 技术分类规则、年度目标值与料号覆写配置
├── src/
│   ├── etl.py                    # 数据抽取、清洗、对账审计、JSON快照与Excel回写
│   ├── build_html.py             # 筛选发布字段并生成单文件离线 HTML
│   ├── dashboard/                # 页面模板、样式、脚本、IBM Plex Sans 字体及许可
│   ├── build_ppt.py              # 客户汇报 PPTX 自动化更新（XML + 内嵌 xlsx）
│   └── run_all.py                # 一键全流程入口
├── data/processed/               # 标准化中间 JSON 快照（供多端复用）
├── output/                       # 最终交付产物（HTML / PPTX / 更新版 Excel）
├── present-dataframe.xlsx        # 历史基准台账（只读保留）
├── LCB &CSOT Bi week Meeting field data.pptx  # 客户汇报模板（只读保留）
└── SPEC.md                       # 数据口径与 JSON 契约规范（跨对话协作标准）
```

## 快速运行

将最新月份的 `IFIR_*.csv` 和 `RA_*.csv` 放入 `rawdata/` 目录，在项目根目录执行：

```bash
python src/run_all.py
```

如需指定月份（例如 `202611`）：

```bash
python src/run_all.py --month 202611
```

运行成功后生成：

- `output/LCB_NB_Field_Data_Monitor_<YYYYMM>.html`
- `output/LCB &CSOT Bi week Meeting field data_<YYYYMM>.pptx`
- `output/present-dataframe_<YYYYMM>.xlsx`

`run_all.py` 使用现有料号映射；需要刷新映射时单独执行 `python src/build_pn_mapping.py --month YYYYMM`。

### 只更新离线看板

已有 `data/processed/field_data_202611.json` 时，可在项目根目录单独构建并检查 HTML。以下命令不运行 ETL，也不读取原始导出、历史台账或 PPT 模板。

```bash
python -B src/build_html.py --month 202611
python -B -m unittest discover -s tests -p test_dashboard.py -v
```

可选的浏览器验收命令为 `node tests/check_dashboard.cjs`，需 Node.js 能加载 `playwright`，默认调用本机 Chrome。设置环境变量 `DASHBOARD_BROWSER=msedge` 可改用 Edge。脚本仅在临时浏览器配置中打开本地 HTML，离线核对导出、筛选、预警跳转和不同窗口宽度。

看板采用 IBM Carbon 浅色风格。总览按超出目标的差值排列预警，点击华星机种可检索关联料号，点击行尾箭头可查看分区趋势与当月华星机种失效明细。多维趋势支持按图、合并六分区和机种检索结果导出 CSV。

单文件内嵌 [IBM Plex Sans 拉丁可变字体](https://cdn.jsdelivr.net/npm/@fontsource-variable/ibm-plex-sans@5.2.6/files/ibm-plex-sans-latin-wght-normal.woff2)和[字体许可](src/dashboard/OFL.txt)，中文使用系统字体。构建和查阅均无需联网。

## 环境要求

- Python 3.10+
- 已安装：`pandas`、`openpyxl`、`PyYAML`（无需 `python-pptx`、无需 `matplotlib`、无需外网连接）
