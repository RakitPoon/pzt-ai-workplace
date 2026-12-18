# 2026-12-17-11 验证摘要

- 单元测试：`python -B -m unittest discover -s tests -p "test_*.py"`，19 项全部通过。
- 浏览器回归：本机 Chrome，通过 90 份离线 CSV、72 个分区、预警与机种检索、4 页和 5 种窗口宽度。
- 刷新：`build_pn_mapping.py --month 202611` 后执行 `run_all.py --month 202611`；映射 162 项，JSON 与 Excel 更新，HTML 与 PPTX 重新生成后内容未变。
- 质量守卫：market_exclusions 17（12 PENDING + 5 TOUCH，2 件 / 16 MM）；history_exclusions 57（37 PENDING、18 TOUCH、2 UNCLASSIFIED）；审计 18 已采纳、9 待复核。
- 产物大小：JSON 757,475 B、HTML 385,940 B、Excel 276,273 B、PPTX 5,606,820 B。
- 权限：本次 `run_all` 与浏览器回归使用临时完全权限；`worklog` 与项目目录的普通 sandbox shell 写入仍被拒。
