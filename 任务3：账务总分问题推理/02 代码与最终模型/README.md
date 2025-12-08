# 账务总分问题推理 - 代码与最终模型

> **项目名称**: 财务智能体项目 (Financial Intelligence Agent)
> **团队**: 朝阳学子队
> **版本**: v2.0
> **最后更新**: 2025-11-15

---

## 📋 目录

- [项目概述](#项目概述)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [数据说明](#数据说明)
- [环境要求](#环境要求)
- [快速开始](#快速开始)
- [核心功能](#核心功能)
- [技术栈](#技术栈)
- [性能指标](#性能指标)
- [重要说明](#重要说明)

---

## 项目概述

### 🎯 项目简介

本项目是一套基于人工智能的**银行对账智能分析系统**，专为金融机构的财务数据分析和异常检测设计。系统能够：

- **智能对话分析**: 基于LangChain ReAct Agent的智能推理能力，支持自然语言查询
- **大数据处理**: 支持346M条记录、20GB级数据库查询，秒级响应
- **会话隔离**: 多租户数据隔离架构，支持用户自定义CSV数据上传分析
- **实时分析**: 结合PandasAI 3.0进行数据可视化和智能推理
- **专业财务**: 内置银行业务规则和合规检查，支持总分核对、传票追溯等专业场景

### 🏆 核心价值

| 业务场景 | 传统方式 | 智能体方式 | 效率提升 |
|---------|---------|-----------|---------|
| **总分不平检查** | 手工SQL查询 | 自然语言提问 | **80%** |
| **异常数据分析** | 人工分析报表 | AI智能推理 | **90%** |
| **数据导入验证** | 手工检查 | 自动Schema验证 | **95%** |
| **业务规则查询** | 查阅文档 | 对话式查询 | **85%** |

---

## 系统架构

### 架构层次

```
┌─────────────────────────────────────────────────┐
│               用户层 (User Layer)                 │
│           Web浏览器、移动端浏览器                  │
└─────────────────────────────────────────────────┘
                      ↓ HTTP/HTTPS
┌─────────────────────────────────────────────────┐
│            展示层 (Presentation Layer)            │
│         Streamlit前端 (端口8501)                  │
│    • 智能对话界面  • CSV上传  • 数据可视化         │
└─────────────────────────────────────────────────┘
                      ↓ REST API
┌─────────────────────────────────────────────────┐
│              服务层 (Service Layer)               │
│         FastAPI后端 (端口8000)                    │
│  • LangChain ReAct Agent  • 会话管理器            │
│  • API接口层            • 业务规则引擎             │
└─────────────────────────────────────────────────┘
                      ↓ 工具调用
┌─────────────────────────────────────────────────┐
│               AI层 (AI Layer)                     │
│  • 阿里云千问API  • PandasAI分析器                 │
│  • 业务规则引擎   • 智能路由决策                   │
└─────────────────────────────────────────────────┘
                      ↓ 数据查询
┌─────────────────────────────────────────────────┐
│             数据层 (Data Layer)                   │
│  • 主数据库(financial_data.db - 20GB)             │
│  • 会话数据库(sessions/*.db)                      │
│  • 业务规则库(scripts/)                           │
└─────────────────────────────────────────────────┘
```

### 关键组件

#### 1. **前端组件 (Streamlit)**
- **文件**: `src/app.py` (905行)
- **功能**:
  - 用户交互界面
  - 智能对话功能
  - CSV文件上传（支持4类财务表）
  - 数据可视化展示
  - 查询历史管理

#### 2. **后端API (FastAPI)**
- **文件**: `src/api.py`
- **主要端点**:
  ```
  GET  /health                      - 健康检查
  POST /query                       - 智能查询分析
  POST /query_with_file             - 带CSV文件的查询
  POST /upload_table_data/{type}    - 4表专业上传
  POST /sessions/create             - 创建用户会话
  GET  /table_schemas               - 获取表结构定义
  ```

#### 3. **智能体核心 (LangChain)**
- **文件**: `src/agent_core.py` (2,797行)
- **核心工具链**:
  1. `query_balance_analysis_optimized` - 总分不平分析
  2. `query_voucher_details_optimized` - 传票明细查询
  3. `list_all_imbalanced_subjects` - 不平科目列表
  4. `pandasai_analysis` - PandasAI智能分析
  5. `comprehensive_business_reasoning` - 综合业务推理

---

## 目录结构

由于本提交包对大文件进行了特殊处理，实际运行环境的完整目录结构如下：

```
02 代码与最终模型/
├── README.md                      # 本文件
├── data/                          # 数据目录（详见数据目录说明.md）
│   ├── 数据目录说明.md              # 数据目录完整说明文档
│   ├── financial_data.db          # 主数据库（20GB，未包含）
│   ├── backups/                   # 数据库备份目录
│   ├── sessions/                  # 会话隔离数据库目录
│   └── uploads/                   # 用户上传文件临时存储
├── src/                           # 源代码目录
│   ├── app.py                     # Streamlit前端主文件
│   ├── api.py                     # FastAPI后端主文件
│   ├── agent_core.py              # LangChain智能体核心
│   ├── pandasai_analyzer.py       # PandasAI分析器
│   ├── chatglm_optimized.py       # LLM优化模块
│   └── ...
├── scripts/                       # 数据处理脚本
│   ├── data_import_batch.py       # 批量数据导入脚本
│   ├── import_bptvchh_only.py     # 单表导入脚本
│   └── download_database.sh       # 数据库下载脚本
├── deploy/                        # 部署脚本
│   ├── start_server.sh            # 服务启动脚本
│   └── supervisor.conf            # Supervisor配置
├── requirements.txt               # Python依赖清单
├── start_local.sh                 # 本地启动脚本（macOS）
├── stop_local.sh                  # 服务停止脚本
├── .env.example                   # 环境变量模板
└── DEPLOYMENT_GUIDE.md            # 部署指南

**未包含的完整目录**（在实际运行环境中存在）：
├── logs/                          # 运行日志目录
├── assets/                        # 静态资源
├── exports/                       # 导出文件目录
└── plots/                         # 图表缓存目录
```

---

## 数据说明

### ⚠️ 重要提示

由于**数据库文件体积巨大**（约20GB），`data/financial_data.db` 文件**未包含在本提交包中**。

完整的数据说明文档请参阅：
```
data/数据目录说明.md
```

### 数据概览

- **数据库文件**: `data/financial_data.db`
- **文件大小**: 约20GB
- **记录总数**: **346,558,805条**
- **数据格式**: DuckDB列式数据库
- **时间跨度**: 2025-06-01 至 2025-06-10 (10天财务数据)

### 数据表结构（4个主表）

| 表名 | 记录数 | 用途 |
|-----|-------|------|
| **aitrp06_table** | 591,664 | 总分核对结果表（总分不平检测） |
| **aitbb02_table** | 215,476,688 | 分户余额表（分户账余额查询） |
| **bptvchh_table** | 123,210,618 | 传票历史表（传票明细查询） |
| **bptfhist_table** | 7,279,835 | 金融交易历史表（金融交易流水查询） |

### 业务规则表（5个）

1. `business_rules` - 业务规则主表 (43条)
2. `exception_handling_rules` - 异常处理规则 (15条)
3. `reconciliation_rules` - 总分核对规则 (9条)
4. `padding_mechanism_rules` - 垫平机制规则 (6条)
5. `subsystem_interface_rules` - 子系统接口规则 (6条)

### 数据库性能指标

- **查询速度**: 6.9ms (精确科目号查询)
- **优化前性能**: 811ms
- **性能提升**: **117倍** (11,620%!)
- **内存占用**: 零拷贝加载技术，峰值 < 400MB
- **导入速度**: 平均 227,000 条/秒

### 如何获取完整数据库

详见 `data/数据目录说明.md` 文档中的三种方法：

1. **使用下载脚本**（推荐）:
   ```bash
   bash scripts/download_database.sh
   ```

2. **手动放置数据库文件**:
   ```bash
   cp /path/to/financial_data.db data/
   ```

3. **重新导入原始数据**:
   ```bash
   python scripts/data_import_batch.py
   # 预计耗时：约107分钟
   # 预计生成：20GB数据库文件
   ```

---

## 环境要求

### 硬件要求

| 组件 | 最低配置 | 推荐配置 | 备注 |
|-----|---------|---------|------|
| **CPU** | 4核心 | 8核心+ | 支持并发查询 |
| **内存** | 8GB | 16GB+ | 大数据处理 |
| **存储** | 50GB | 100GB+ | 包含数据库文件 |
| **网络** | 10Mbps | 100Mbps+ | API调用需求 |

### 软件要求

| 软件组件 | 版本要求 | 获取方式 |
|---------|---------|---------|
| **操作系统** | Linux/macOS/Windows | 推荐Ubuntu 20.04+ |
| **Python** | 3.11+ | python.org |
| **pip** | 23.0+ | 随Python安装 |
| **Git** | 2.30+ | git-scm.com |

### 外部依赖

**必需服务**：
- ✅ 阿里云千问API密钥
- ✅ 网络连接（API调用）

**可选服务**：
- Nginx（反向代理）
- Supervisor（进程管理）
- 监控服务（Prometheus等）

---

## 快速开始

### 1. 环境准备

```bash
# 克隆项目或解压提交包
cd "02 代码与最终模型"

# 创建Python虚拟环境（推荐使用conda）
conda create -n financial-agent python=3.11
conda activate financial-agent

# 或使用venv
python3.11 -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows
```

### 2. 安装依赖

```bash
# 安装Python依赖
pip install -r requirements.txt

# 验证核心依赖
python -c "import fastapi, streamlit, langchain; print('✅ 核心依赖安装成功')"
```

### 3. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑环境变量
nano .env
```

**必需配置项**:
```bash
# 阿里云千问API配置
DASHSCOPE_API_KEY=sk-your-api-key-here
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1

# 数据库配置
DATABASE_PATH=data/financial_data.db

# 服务配置
HOST=0.0.0.0
BACKEND_PORT=8000
FRONTEND_PORT=8501
```

### 4. 准备数据库

参考 `data/数据目录说明.md` 中的方法获取完整数据库文件。

### 5. 启动服务

#### 方法1：使用启动脚本（macOS）
```bash
./start_local.sh
```

#### 方法2：手动启动
```bash
# 终端1 - 启动后端
python -m uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload

# 终端2 - 启动前端
streamlit run src/app.py --server.port 8501
```

### 6. 访问系统

- **前端界面**: http://localhost:8501
- **后端API**: http://localhost:8000
- **API文档**: http://localhost:8000/docs

### 7. 验证运行

```bash
# 健康检查
curl http://localhost:8000/health

# 预期返回：
# {"status":"healthy","database_status":"connected","agent_status":"ready","tables_count":23}
```

---

## 核心功能

### 1. 智能对话分析

**功能描述**:
- 用户通过自然语言提问，系统自动理解意图并选择合适的工具进行分析
- 支持中文财务术语，如"总分不平"、"传票明细"、"科目余额"等

**示例查询**:
```
用户: "科目01018114为什么总分不平？"
智能体:
  → 调用 query_balance_analysis_optimized
  → 调用 query_voucher_details_optimized
  → 调用 comprehensive_business_reasoning
  → 返回完整分析报告
```

### 2. 多日期查询

**功能描述**:
- 支持单个日期、日期范围、多日期对比等多种查询模式
- 智能体自动从自然语言中提取日期参数

**支持的日期格式**:
- 单个日期: "2025年6月2日"
- 日期范围: "6月2日到6月10日"
- 多日期对比: "对比6月2日和6月10日"

### 3. CSV数据上传分析

**功能描述**:
- 支持4类财务表的专业上传（aitrp06、aitbb02、bptvchh、bptfhist）
- 自动Schema验证，确保数据结构匹配
- 会话隔离，每个用户独立的数据空间
- 动态工具注册，上传后自动可查询

**上传限制**:
- 最大文件大小: 200MB
- 支持格式: CSV
- 列数要求: 严格匹配表定义

### 4. 数据可视化

**功能描述**:
- PandasAI自动生成图表
- 支持柱状图、折线图、表格预览
- 实时渲染查询结果

### 5. 业务规则查询

**功能描述**:
- 查询内置的银行业务规则
- 支持异常处理规则、总分核对规则、垫平机制规则等
- 对话式查询，无需记忆规则编号

---

## 技术栈

### 核心技术

| 组件 | 技术栈 | 版本 |
|-----|--------|------|
| **前端界面** | Streamlit | 1.45.1 |
| **后端API** | FastAPI | 0.119.1 |
| **智能体引擎** | LangChain | 1.0.1 |
| **数据分析** | PandasAI | 3.0.0 |
| **数据库** | DuckDB | 1.4.1 |
| **AI模型** | 阿里云千问 (DashScope) | - |
| **LLM接口** | LiteLLM | - |

### 完整依赖清单

详见 `requirements.txt` 文件，主要依赖包括：

```
fastapi==0.119.1
streamlit==1.45.1
langchain==1.0.1
pandasai==3.0.0
duckdb==1.4.1
python-dotenv==1.0.0
uvicorn[standard]==0.32.1
plotly>=5.20
```

---

## 性能指标

### 查询性能

| 查询类型 | 响应时间 | 数据量 | 性能评级 |
|---------|---------|--------|---------|
| **精确科目号查询** | 6.9ms | 591K记录 | 🎉 优秀 |
| **传票明细查询** | 23.7ms | 123M记录 | ✅ 良好 |
| **差额范围查询** | 3.8ms | 591K记录 | 🎉 优秀 |
| **智能对话分析** | 10-45秒 | 多表联合 | ✅ 良好 |

### 系统性能

- **数据库查询**: 6.9ms (超目标717%)
- **API响应**: <2秒
- **文件上传**: 15-25秒 (125MB CSV)
- **智能分析**: 10-15秒
- **并发支持**: FastAPI + 会话隔离

### 数据规模

- **总记录数**: 346,558,805条
- **数据库大小**: 20GB
- **主数据表**: 4个
- **业务规则表**: 5个
- **索引数量**: 5个

---

## 重要说明

### 1. 数据安全

- ✅ **主数据库保护**: `financial_data.db` 设为只读保护
- ✅ **定期备份**: 自动备份到 `data/backups/` 目录
- ✅ **会话隔离**: 用户数据与主库完全隔离

### 2. 磁盘空间要求

**至少 50GB 可用空间**：
- 数据库: 20GB
- 备份: 20GB
- 会话数据: 10GB

### 3. 内存要求

**建议 8GB+ 系统内存**：
- 基础运行: 4GB
- 复杂查询: 8GB+

### 4. 数据来源

- ✅ 所有数据来自真实银行财务系统
- ✅ 已脱敏处理，符合数据安全规范
- ✅ 数据结构完全匹配生产环境

### 5. 技术支持

如需获取完整数据库文件或遇到数据相关问题，请参考：
- `data/数据目录说明.md` - 数据详细说明
- `DEPLOYMENT_GUIDE.md` - 部署指南
- `README.txt` - 项目总览

---

## 系统监控与日志

### 日志文件位置

```
logs/
├── backend.log              # 后端运行日志
├── frontend.log             # 前端运行日志
├── backend.pid              # 后端进程ID
└── frontend.pid             # 前端进程ID
```

### 日志查看命令

```bash
# 实时查看后端日志
tail -f logs/backend.log

# 实时查看前端日志
tail -f logs/frontend.log

# 查看错误日志
grep -i "error\|exception" logs/backend.log | tail -20
```

---

## 故障排除

### 常见问题

#### 1. ModuleNotFoundError
```bash
# 确保在项目根目录且使用包导入方式
cd "02 代码与最终模型"
python -m uvicorn src.api:app  # ✅ 正确
python src/api.py              # ❌ 错误
```

#### 2. 数据库连接失败
```bash
# 检查数据库文件
ls -la data/financial_data.db

# 如果文件不存在，下载数据库
bash scripts/download_database.sh
```

#### 3. 端口占用
```bash
# 检查端口占用
lsof -i :8000  # 后端端口
lsof -i :8501  # 前端端口

# 终止占用进程
kill -9 <PID>
```

---

## 版本历史

### v2.0 (2025-11-15)
- ✅ 数据库索引重建，性能提升117倍
- ✅ 会话隔离架构完整实现
- ✅ 4表专用上传系统
- ✅ 前端UI用户体验优化
- ✅ CSV拖拽对话功能

### v1.0 (初始版本)
- 基础智能对话功能
- 单日期数据查询
- 简单CSV上传

---

## 联系方式

**技术支持**: financial-agent@company.com
**项目文档**: 参见 `data/数据目录说明.md` 和 `DEPLOYMENT_GUIDE.md`
**团队**: 朝阳学子队

---

**最后更新**: 2025-11-15
**数据版本**: v2.0
**数据库引擎**: DuckDB 1.4.1
**AI模型**: 阿里云千问 (DashScope)
