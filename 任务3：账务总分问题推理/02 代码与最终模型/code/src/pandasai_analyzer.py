"""
PandasAI 财务可视化分析器

封装 PandasAI Agent，负责：
1. 生成自然语言分析摘要
2. 输出可视化需要的结构化数据（如 TOP 科目差额列表）
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Any, List

import pandas as pd

# 强制使用非交互式绘图后端，避免Matplotlib弹窗
os.environ.setdefault("MPLBACKEND", "Agg")
try:
    import matplotlib

    matplotlib.use("Agg", force=True)
except Exception:  # pragma: no cover - 后端缺失Matplotlib时跳过
    pass


class FinancialDataAnalyzer:
    """基于 PandasAI 的财务数据分析器"""

    def __init__(self):
        try:
            from pandasai.agent import Agent  # pylint: disable=import-error
            from pandasai_litellm.litellm import LiteLLM  # pylint: disable=import-error
        except ImportError as exc:
            raise RuntimeError("PandasAI 依赖未安装") from exc

        api_key = os.getenv("DASHSCOPE_API_KEY") or os.getenv("QIANWEN_API_KEY")
        base_url = os.getenv("DASHSCOPE_BASE_URL") or os.getenv("QIANWEN_BASE_URL")
        model = os.getenv("DASHSCOPE_MODEL") or "openai/qwen-plus"

        if not api_key:
            raise RuntimeError("未配置 DASHSCOPE_API_KEY/QIANWEN_API_KEY，无法初始化 PandasAI")

        self._agent_cls = Agent
        self._llm = LiteLLM(
            model=model,
            api_key=api_key,
            base_url=base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )

    def analyze_balance_differences(self, df: pd.DataFrame, query: str) -> Dict[str, Any]:
        """对不平数据执行自然语言 + 可视化分析"""
        if df is None or df.empty:
            return {
                "status": "empty",
                "analysis_text": "当前筛选条件下未发现总分不平数据。",
                "data_shape": (0, 0),
                "table_preview": [],
                "chart_data": [],
            }

        prompt = (
            "你是一名银行财务分析师，请基于提供的 DataFrame 回答问题。"
            "必须返回简洁段落，说明：1) 总共多少条不平记录；2) 差额最大的前3个科目或机构；"
            "3) 需要重点关注的风险。"
            f"问题：{query}"
        )

        charts_dir = Path("exports/charts")
        charts_dir.mkdir(parents=True, exist_ok=True)
        existing_charts = {p.name for p in charts_dir.glob("*.png")}

        try:
            agent = self._agent_cls(
                [df],
                config={
                    "llm": self._llm,
                    "enable_cache": True,
                    "save_logs": False
                }
            )
            analysis_text = agent.chat(prompt)
            success = True
            chart_image = None

            # 捕获新增的图像文件，优先取最新
            new_charts = sorted(
                [p for p in charts_dir.glob("*.png") if p.name not in existing_charts],
                key=lambda path: path.stat().st_mtime,
                reverse=True
            )
            if new_charts:
                chart_image = str(new_charts[0])
                # 若PandasAI仅返回图片路径，替换成友好提示
                if isinstance(analysis_text, str):
                    candidate = analysis_text.strip()
                    if candidate.endswith(Path(chart_image).name):
                        analysis_text = "已生成可视化图表，详见下方图像。"
        except Exception as exc:
            analysis_text = f"PandasAI分析失败: {exc}"
            success = False
            chart_image = None

        table_preview = df.head(100).to_dict(orient="records")
        chart_data = self._build_chart_data(df)

        return {
            "status": "success" if success else "error",
            "analysis_text": analysis_text,
            "data_shape": df.shape,
            "table_preview": table_preview,
            "chart_data": chart_data,
            "chart_image": chart_image,
        }

    @staticmethod
    def _build_chart_data(df: pd.DataFrame) -> List[Dict[str, Any]]:
        """构造可视化数据：按差额绝对值排序的前10条"""
        numeric_df = df.copy()
        if "总分差额" in numeric_df.columns:
            numeric_df["abs_diff"] = numeric_df["总分差额"].abs()
            top_df = numeric_df.nlargest(10, "abs_diff")
        else:
            top_df = numeric_df.head(10)

        fields = [col for col in ["机构号", "科目号", "币种", "总分差额"] if col in top_df.columns]
        result = []
        for _, row in top_df.iterrows():
            item = {field: row[field] for field in fields}
            if "abs_diff" in row:
                item["abs_diff"] = row["abs_diff"]
            result.append(item)
        return result
