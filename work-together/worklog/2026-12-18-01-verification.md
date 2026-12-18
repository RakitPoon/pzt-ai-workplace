# 2026-12-18-01 HTML 调整验证摘要

- 单元测试：`python -B -m unittest discover -s tests -p "test_*.py"`，20 项全部通过。
- 浏览器回归：本机 Chrome，`PASS chrome: 51 offline CSV downloads, model detail, alerts, models, 4 pages and 5 sizes`。
- 标准 OLED 与 `WPE009Z21-1` 已从 HTML 数据中剔除；IJP OLED 仍独立保留。预警由 7 项变为 5 项。
- 术语：定稿→fix，索赔→失效，出货量→volume。
- 趋势明细：仅列 fix 月失效数 > 0 的华星型号，列华星型号 / 整机机型 / volume（RA 为 MM）/ 失效数 / DPPM；单图、六分区和详情 CSV 同步。
- 产物：HTML 373,932 B；JSON、Excel、PPTX 未重新生成或修改。
- 代表性截图：`worklog/screenshots/2026-12-18-01-trends.png`、`2026-12-18-01-tooltip.png`、`2026-12-18-01-detail.png`。
