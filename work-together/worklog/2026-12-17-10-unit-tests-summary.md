# 2026-12-17-10 单元测试摘要

- 命令：`python -B -m unittest discover -s LCB-NB-field-data\tests -p "test_*.py"`
- 结果：19 项运行，15 项通过，4 项失败。
- 失败：`test_closed_month_totals`、`test_confirmed_touch_parts_excluded_from_panel_totals`、`test_ijp_separate_from_lcd_and_oled`、`test_prior_decisions_and_workbook`，均在 `tests/test_reconciliation.py`。
- 核对：当前 5 开头待定料号和 Touch FRU/Lab 规则改变了 YTD、固定月出货量、历史排除清单和复核差异；测试仍按前两件 Touch 的旧预期断言。
- 说明：完整 pytest 输出未保留为文本；本摘要只记录上述结果与失败用例。
