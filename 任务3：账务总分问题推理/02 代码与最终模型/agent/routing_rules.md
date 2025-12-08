# 智能体路由规则（摘要）

本规则来自 `src/agent_core.py` 中的 `SessionDataSourceManager.route_query`、`FinancialAgentOptimized._legacy_routing` 与意图分类器。

- 数据源路由（SessionDataSourceManager.route_query）：
  - 无 `session_id` → 主数据库（main）
  - 包含“上传/自定义/CSV/文件”等关键词 → 优先会话数据库；若同时包含“对比/差异/关联”等 → 走 `correlation_analysis`（主库 + 会话库）
  - 包含“对比/差异/比较”等但无上传 → 主库内对比
  - 包含标准财务术语（科目/机构/总分不平/余额/传票/币种） → 主数据库
  - 其余：若存在 `session_id` → 会话数据库，否则主库

- 意图分类（简）：
  - `specific_analysis`：包含明确“机构/科目/币种/传票”等特定实体 → 直接 SQL（高性能）
  - `statistical_query`：统计/汇总 → PandasAI（自然语言）
  - `exploratory_query`：为什么/如何/原因/why/how → PandasAI +（必要时）LLM
  - `data_retrieval`：列出/显示/查找/show/list/find → PandasAI（检索）

- 处理策略：
  1) 若为特定实体 → `analyze_imbalance_fast()` 直连 DuckDB，提取 `rows` 与 `key_case`，需要解释时调用 LLM 摘要。
  2) 若为统计/探索/检索 → 构造 DataFrame（支持日期过滤）→ PandasAI 生成摘要与图表。
  3) 上传 CSV 后 → 注册动态工具 `query_{table}` 与 `correlate_{table}`；ReAct 工具集实时扩展。

- 日期过滤（DSL）：
  - 支持 `YYYYMMDD`/`YYYY-MM-DD`/逗号分隔；模式：单日/范围/多日对比
  - 分区键条件构造：`_build_partition_condition()`；日期列条件：`_build_date_column_condition()`

