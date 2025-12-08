# ============================================================
# 财枢智擎 FinAxis Engine - 项目结构说明
# ============================================================

## 目录结构

```
FinAxis-Engine/
│
├── README.md                           # 项目主文档
├── LICENSE                             # MIT开源许可证
├── requirements.txt                    # Python依赖配置
├── .gitignore                          # Git忽略规则
├── .env.example                        # 环境变量模板
├── start_local.sh                      # 本地启动脚本
│
├── docs/                               # 文档资源
│   ├── images/                         # README图片资源
│   └── STRUCTURE.md                    # 本文件
│
├── 任务1：账务知识库搭建/               # 模块1: RAG知识库
│   ├── 01 知识库本体结构文档.md
│   ├── 02 智能交互接口文档.md
│   ├── 03 知识处理组件文档.md
│   ├── 06 项目交付成果总览.md
│   ├── README.txt
│   └── 05 项目源代码/
│       ├── main_app.py                 # 主入口
│       ├── run_app.py                  # 启动脚本
│       ├── src/
│       │   ├── rag_modules/            # RAG检索增强模块
│       │   ├── kg_modules/             # 知识图谱模块
│       │   └── memoryos_modules/       # MemoryOS集成
│       └── memoryos-pypi/              # MemoryOS核心库
│
├── 任务2：长对话上下文管理引擎构建/      # 模块2: 长对话记忆
│   ├── readme.txt
│   ├── 成果交付报告/
│   ├── 微调大模型模块/
│   └── 长记忆模块/                      # 短/中/长期记忆实现
│       ├── memoryos.py
│       ├── short_term.py
│       ├── mid_term.py
│       └── long_term.py
│
├── 任务3：账务总分问题推理/              # 模块3: ReAct智能体 (核心)
│   ├── README.txt
│   ├── 01 智能体架构设计文档.docx
│   ├── 03 测试验证报告.docx
│   ├── 04 部署手册.docx
│   ├── 05 算法专项指标.docx
│   └── 02 代码与最终模型/
│       ├── README.md
│       ├── code/
│       │   └── src/
│       │       ├── agent_core.py       # ReAct智能体核心 (2797行)
│       │       ├── api.py              # FastAPI后端 (1561行)
│       │       ├── app.py              # Streamlit前端
│       │       └── pandasai_analyzer.py
│       ├── model/prompts/              # 提示词模板
│       ├── configs/                    # 配置文件
│       └── deploy/                     # 部署配置
│
└── 技术文档：基于 LLM 的账务智能体.docx  # 完整技术文档
```

## 核心代码文件说明

| 文件 | 行数 | 功能描述 |
|------|------|----------|
| `agent_core.py` | 2797 | ReAct智能体核心，包含会话管理、工具调用、推理链 |
| `api.py` | 1561 | FastAPI后端API，提供RESTful接口 |
| `app.py` | ~800 | Streamlit前端界面 |
| `memoryos.py` | ~300 | 三层记忆系统主类 |
| `custom_rag_with_kg.py` | ~600 | RAG+知识图谱检索模块 |

## 数据文件说明

项目运行需要以下数据文件（不包含在Git仓库中）：

1. **主数据库**: `data/financial_data.db` (~20GB)
   - 包含3.46亿条银行账务记录
   - 需单独下载或准备

2. **嵌入模型**: `models/all-MiniLM-L6-v2/`
   - 首次运行会自动下载
   - 或手动从HuggingFace下载

## 环境变量

必需配置（在`.env`文件中）：
- `DASHSCOPE_API_KEY`: 阿里云千问API密钥
