<p align="center">
  <img src="docs/images/banner.png" alt="财枢智擎 FinAxis Engine" width="800"/>
</p>

<h1 align="center">财枢智擎 · FinAxis Engine</h1>

<p align="center">
  <b>基于 ReAct Agent + RAG 的银行账务总分核对智能诊断系统</b>
</p>

<p align="center">
  <a href="#-核心特性">核心特性</a> •
  <a href="#-系统演示">系统演示</a> •
  <a href="#-快速开始">快速开始</a> •
  <a href="#-系统架构">系统架构</a> •
  <a href="#-技术栈">技术栈</a> •
  <a href="#-性能指标">性能指标</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/LangChain-1.0.1-green?logo=chainlink&logoColor=white" alt="LangChain"/>
  <img src="https://img.shields.io/badge/FastAPI-0.119-teal?logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Streamlit-1.45-red?logo=streamlit&logoColor=white" alt="Streamlit"/>
  <img src="https://img.shields.io/badge/DuckDB-1.4-yellow?logo=duckdb&logoColor=white" alt="DuckDB"/>
  <img src="https://img.shields.io/badge/License-MIT-purple" alt="License"/>
</p>

---

## 项目简介

**财枢智擎 (FinAxis Engine)** 是一套面向银行业的 **AI 账务智能分析系统**，融合知识图谱、语义理解与智能推理技术，助力银行迈向智能财务新纪元。

系统核心解决银行业 **"总分不平"** 这一共性痛点问题，通过自然语言对话实现：

- **智能对账诊断**：秒级定位科目差额，自动追溯异常根因
- **多轮深度推理**：支持跨数十轮的专业财务对话，保持语义连贯
- **可解释 AI 审计**：完整记录推理链，满足金融合规要求

<p align="center">
  <img src="docs/images/homepage.png" alt="系统主页" width="800"/>
</p>

---

## 核心特性

### 三大核心能力

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          财枢智擎 核心能力矩阵                              │
├────────────────┬─────────────────────────┬───────────────────────────────┤
│      能力       │          描述           │          技术亮点              │
├────────────────┼─────────────────────────┼───────────────────────────────┤
│   账务知识库    │ 多层次权威知识体系        │ FAISS向量索引 + NetworkX图谱   │
│                │ RAG + 知识图谱双通道检索  │                               │
├────────────────┼─────────────────────────┼───────────────────────────────┤
│   长对话记忆    │ 短/中/长期三层记忆架构    │ MemoryOS 自研记忆系统          │
│                │ 跨轮次语义追踪           │ 热度驱动迁移 + LFU驱逐         │
├────────────────┼─────────────────────────┼───────────────────────────────┤
│   智能推理      │ ReAct Agent 自主决策     │ LangChain + 阿里云千问         │
│                │ 43条业务规则引擎         │ 五阶段引导式推理链              │
└────────────────┴─────────────────────────┴───────────────────────────────┘
```

### 业务价值

```
┌─────────────────────────────────────────────────────────────┐
│                    效率提升对比                               │
├─────────────────┬─────────────┬─────────────┬───────────────┤
│    业务场景      │   传统方式   │  智能体方式  │   效率提升     │
├─────────────────┼─────────────┼─────────────┼───────────────┤
│  总分不平检查    │  手工SQL查询 │ 自然语言提问 │     80%       │
│  异常数据分析    │  人工分析报表 │  AI智能推理  │     90%       │
│  数据导入验证    │   手工检查   │ 自动Schema验证│     95%       │
│  业务规则查询    │   查阅文档   │  对话式查询  │     85%       │
└─────────────────┴─────────────┴─────────────┴───────────────┘
```

---

## 系统演示

### 智能金融问答系统

基于 RAG + 知识图谱的智能问答，支持多格式文档上传与语义检索。

<p align="center">
  <img src="docs/images/qa-system.png" alt="智能金融问答系统" width="800"/>
</p>

**主要功能：**
- 多格式文档上传 (PDF/Word/Excel/TXT/MD)
- 向量检索 + 知识图谱双通道召回
- 知识图谱可视化展示
- 多轮对话记忆与上下文管理

### 账务总分问题推理平台

专业的银行对账智能分析系统，支持 3.46 亿条记录秒级响应。

<p align="center">
  <img src="docs/images/reasoning-platform.png" alt="账务总分问题推理平台" width="800"/>
</p>

**核心能力：**
- 五阶段引导式推理链（定位峰值 → 深挖科目 → 凭证追溯 → 上传对比 → 整改蓝图）
- 四类财务表专业上传（总分核对表/分户余额表/传票历史表/金融交易表）
- PandasAI 智能可视化分析
- 会话级物理隔离，多租户安全

### ReAct 推理过程展示

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        ReAct Agent 推理循环                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   用户问题: "科目01018114为什么总分不平？"                                 │
│                                                                         │
│   ┌─────────┐     ┌─────────┐     ┌─────────────┐                       │
│   │ Thought │ ──▶ │ Action  │ ──▶ │ Observation │ ──┐                   │
│   │ 思考    │     │ 行动    │     │ 观察结果     │   │                   │
│   └─────────┘     └─────────┘     └─────────────┘   │                   │
│        ▲                                            │                   │
│        └────────────────────────────────────────────┘                   │
│                                                                         │
│   [轮次1] Thought: 需要查询科目01018114的差额情况                         │
│           Action: query_balance_analysis(subject="01018114")            │
│           Observation: 差额 +3,456,789.00 元                            │
│                                                                         │
│   [轮次2] Thought: 差额较大，需要追溯传票明细                              │
│           Action: query_voucher_details(subject="01018114")             │
│           Observation: 发现3笔异常传票...                                │
│                                                                         │
│   [轮次3] Thought: 已定位问题，生成诊断报告                                │
│           Action: comprehensive_reasoning(...)                          │
│           Final Answer: 【诊断报告】科目01018114不平原因...               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

<p align="center">
  <img src="docs/images/reasoning-chain.png" alt="ReAct推理链" width="800"/>
</p>

---

## 系统架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      用户层 (User Layer)                                │
│                   Web浏览器 / 移动端浏览器                               │
└─────────────────────────────────────────────────────────────────────────┘
                                  │ HTTP/HTTPS
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    展示层 (Presentation Layer)                          │
│                   Streamlit 前端 (端口 8501)                            │
│          • 智能对话界面  • CSV上传  • 数据可视化  • KG展示               │
└─────────────────────────────────────────────────────────────────────────┘
                                  │ REST API
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     服务层 (Service Layer)                              │
│                   FastAPI 后端 (端口 8000)                              │
│     • LangChain ReAct Agent  • 会话管理器  • 业务规则引擎                │
└─────────────────────────────────────────────────────────────────────────┘
                                  │ 工具调用
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       AI 层 (AI Layer)                                  │
│    • 阿里云千问 API  • PandasAI 分析器  • 规则推理引擎  • RAG/KG检索      │
└─────────────────────────────────────────────────────────────────────────┘
                                  │ 数据查询
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     数据层 (Data Layer)                                 │
│  • 主数据库 (DuckDB 20GB)  • 会话数据库  • FAISS向量库  • 知识图谱        │
└─────────────────────────────────────────────────────────────────────────┘
```

### 模块交互流程

```
用户问题 ──▶ 意图路由 ──┬──▶ 简单查询 ──▶ SQL引擎 ──▶ 毫秒级响应
                       │
                       └──▶ 复杂分析 ──▶ ReAct Agent ──┬──▶ 规则推理引擎
                                                       ├──▶ PandasAI可视化
                                                       ├──▶ 传票追溯工具
                                                       └──▶ 综合业务推理
                                                                 │
                                                                 ▼
                                                     结构化报告 + 可视化图表
```

### MemoryOS 三层记忆系统

```
┌─────────────────────────────────────────────────────────────────┐
│                  ShortTermMemory (短期记忆)                      │
│            最近 N 轮对话 • 指代消解 • 环形缓冲                     │
└─────────────────────────────────────────────────────────────────┘
                              │ 热度驱动迁移
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   MidTermMemory (中期记忆)                       │
│          主题聚类 • 热量值评估 • LFU驱逐 • FAISS索引              │
└─────────────────────────────────────────────────────────────────┘
                              │ 知识沉淀
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   LongTermMemory (长期记忆)                      │
│          用户画像 • 知识库 • JSON持久化 • 语义检索                │
└─────────────────────────────────────────────────────────────────┘
```

---

## 技术栈

| 层级 | 技术选型 | 版本 | 用途 |
|:---:|:---|:---:|:---|
| **前端** | Streamlit | 1.45.1 | 可视化交互界面 |
| **后端** | FastAPI + Uvicorn | 0.119.1 | RESTful API 服务 |
| **智能体** | LangChain | 1.0.1 | ReAct Agent 推理框架 |
| **数据分析** | PandasAI | 3.0.0 | 自然语言数据分析 |
| **数据库** | DuckDB | 1.4.1 | OLAP 列式数据库 |
| **向量库** | FAISS | - | 高效语义检索 |
| **嵌入模型** | SentenceTransformers | - | all-MiniLM-L6-v2 |
| **大语言模型** | 阿里云千问 | Qwen-Max | DashScope API |
| **记忆系统** | MemoryOS | 自研 | 短/中/长期记忆管理 |
| **知识图谱** | NetworkX + PyVis | - | 图谱构建与可视化 |

---

## 性能指标

### 查询性能

| 查询类型 | 响应时间 | 数据量 | 性能评级 |
|:---|:---:|:---:|:---:|
| 精确科目号查询 | **6.9ms** | 59万记录 | 优秀 |
| 传票明细查询 | 23.7ms | 1.23亿记录 | 良好 |
| 差额范围查询 | 3.8ms | 59万记录 | 优秀 |
| 智能对话分析 | 10-45秒 | 多表联合 | 良好 |

### 系统指标

```
┌────────────────────────────────────────────────────┐
│                   核心性能指标                      │
├────────────────────┬───────────────────────────────┤
│  总记录数           │  346,558,805 条               │
│  数据库大小         │  20 GB                        │
│  数据库查询优化     │  117 倍提升 (811ms → 6.9ms)   │
│  API 响应时间       │  < 2 秒                       │
│  缓存命中率         │  65%                          │
│  系统可用性         │  > 99.9%                      │
└────────────────────┴───────────────────────────────┘
```

---

## 快速开始

### 环境要求

| 组件 | 最低配置 | 推荐配置 |
|:---|:---:|:---:|
| CPU | 4 核心 | 8 核心+ |
| 内存 | 8 GB | 16 GB+ |
| 存储 | 50 GB | 100 GB+ |
| Python | 3.11+ | 3.11 |

### 安装步骤

```bash
# 1. 克隆项目
git clone https://github.com/your-username/FinAxis-Engine.git
cd FinAxis-Engine

# 2. 创建虚拟环境
conda create -n finaxis python=3.11
conda activate finaxis

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入阿里云千问 API Key
# DASHSCOPE_API_KEY=sk-your-api-key-here

# 5. 准备数据库 (约20GB，需单独下载)
# 将 financial_data.db 放入 data/ 目录

# 6. 启动服务
./start_local.sh
```

### 访问系统

| 服务 | 地址 | 说明 |
|:---|:---|:---|
| 前端界面 | http://localhost:8501 | Streamlit UI |
| 后端 API | http://localhost:8000 | FastAPI |
| API 文档 | http://localhost:8000/docs | Swagger UI |

---

## 项目结构

```
FinAxis-Engine/
│
├── README.md                           # 项目说明文档
├── LICENSE                             # MIT开源许可证
├── requirements.txt                    # 统一依赖配置
├── .gitignore                          # Git忽略规则
├── .env.example                        # 环境变量模板
├── start_local.sh                      # 本地启动脚本
│
├── docs/                               # 文档与图片
│   ├── images/                         # README图片资源
│   └── STRUCTURE.md                    # 详细结构说明
│
├── 任务1：账务知识库搭建/               # 模块1: RAG知识库
│   └── 05 项目源代码/
│       ├── src/rag_modules/            # RAG检索增强
│       ├── src/kg_modules/             # 知识图谱
│       └── memoryos-pypi/              # MemoryOS核心
│
├── 任务2：长对话上下文管理引擎构建/      # 模块2: 长对话记忆
│   └── 长记忆模块/                      # 短/中/长期记忆
│
├── 任务3：账务总分问题推理/              # 模块3: ReAct智能体
│   └── 02 代码与最终模型/
│       └── code/src/
│           ├── agent_core.py           # 智能体核心
│           ├── api.py                  # FastAPI后端
│           └── app.py                  # Streamlit前端
│
└── 技术文档：基于 LLM 的账务智能体.docx  # 完整技术文档
```

---

## 核心功能详解

### 1. ReAct 智能推理中枢

系统采用 **Thought → Action → Observation** 循环，自主选择工具组合完成分析任务。

**内置工具链：**

| 工具 | 功能 | 场景 |
|:---|:---|:---|
| `query_balance_analysis` | 总分不平分析 | 差额定位 |
| `query_voucher_details` | 传票明细查询 | 凭证追溯 |
| `list_imbalanced_subjects` | 不平科目列表 | 批量筛查 |
| `pandasai_analysis` | 智能数据分析 | 可视化生成 |
| `comprehensive_reasoning` | 综合业务推理 | 根因诊断 |

### 2. 五层缓存架构

实现 **300-500ms** 极速响应：

```
L1: LLM 响应缓存      → 相同问题直接返回
L2: 数据库查询缓存    → 热点查询复用
L3: 预编译 SQL 缓存   → 零解析开销
L4: 动态批处理合并    → 合并相似请求
L5: 增量推理缓存      → 仅计算变化部分
```

---

## 数据说明

### 主数据表 (4个)

| 表名 | 记录数 | 用途 |
|:---|---:|:---|
| `aitrp06_table` | 591,664 | 总分核对结果表 |
| `aitbb02_table` | 215,476,688 | 分户余额表 |
| `bptvchh_table` | 123,210,618 | 传票历史表 |
| `bptfhist_table` | 7,279,835 | 金融交易历史表 |

### 业务规则表 (5个)

- `business_rules` - 43条核心业务规则
- `exception_handling_rules` - 15条异常处理规则
- `reconciliation_rules` - 9条总分核对规则
- `padding_mechanism_rules` - 6条垫平机制规则
- `subsystem_interface_rules` - 6条子系统接口规则

---

## 部署指南

### Docker 部署 (推荐)

```bash
# 构建镜像
docker build -t finaxis-engine .

# 运行容器
docker run -d -p 8000:8000 -p 8501:8501 \
  -e DASHSCOPE_API_KEY=your-key \
  -v /path/to/data:/app/data \
  finaxis-engine
```

### 生产环境部署

```bash
# 使用 Supervisor 管理进程
supervisord -c deploy/supervisord.conf

# 使用 Nginx 反向代理
nginx -c deploy/nginx.conf
```

---

## 在线体验

> 扫描二维码或访问以下地址在线体验：

| 模块 | 地址 |
|:---|:---|
| 系统主页 | http://8.141.124.118:8503 |
| 智能金融问答 | http://8.141.124.118:8501 |
| 账务推理平台 | http://8.141.124.118:8502 |

---

## 团队信息

**团队名称：** 朝阳学子队

**所属院校：** 对外经济贸易大学

**合作单位：** 苏州银行

---

## 许可证

本项目采用 [MIT License](LICENSE) 开源许可证。

---

## 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

---

## 致谢

- [LangChain](https://github.com/langchain-ai/langchain) - AI应用开发框架
- [DuckDB](https://duckdb.org/) - 高性能分析数据库
- [Streamlit](https://streamlit.io/) - 数据应用开发框架
- [阿里云千问](https://dashscope.console.aliyun.com/) - 大语言模型API

---

<p align="center">
  <b>财枢智擎 · FinAxis Engine</b><br>
  <i>助力银行迈向智能财务新纪元</i>
</p>

<p align="center">
  Copyright © 2025 朝阳学子队 · 对外经济贸易大学
</p>
