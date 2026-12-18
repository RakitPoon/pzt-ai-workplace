# 2026-12-18-02 标题与全量明细验证摘要

- 标题：浏览器页签和页头均由“外场质量月报”改为“市场数据”。
- 趋势明细与 CSV：恢复全部华星型号（含失效数为 0 的型号）；IJP OLED 的零失效型号也会出现。
- 单元测试：`python -B -m unittest discover -s tests -p "test_*.py"`，20 项全部通过。
- 浏览器回归：本机 Chrome，`PASS chrome: 57 offline CSV downloads, model detail, alerts, models, 4 pages and 5 sizes`。
- 产物：HTML 373,887 B；JSON、Excel、PPTX 未修改。
- 代表性截图：`worklog/screenshots/2026-12-18-02-trends.png`、`2026-12-18-02-tooltip.png`、`2026-12-18-02-detail.png`。
