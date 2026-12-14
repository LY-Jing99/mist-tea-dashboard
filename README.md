# MIST TEA · 连锁奶茶品牌经营分析系统

MIST TEA 是一个模拟连锁奶茶品牌的经营分析项目，目标是建立一套真实、可维护、可用于 Business Data Analyst 作品集的系统。

> 当前为 **v1.0 演示版**：15 张表、18 万订单、10 个 API 模块、7 个分析页 + 供应链占位页。  
> 页面数据全部来自后端 API，未硬编码业务数字。

![经营总览](docs/screenshots/p6_overview.png)

- 使用说明：[docs/20_usage_guide.md](docs/20_usage_guide.md)
- 面试介绍指南：[docs/21_interview_guide.md](docs/21_interview_guide.md)
- 面试深度解读：[docs/23_interview_deep_dive.md](docs/23_interview_deep_dive.md)
- 指标与口径速查：[docs/22_metrics_caliber_guide.md](docs/22_metrics_caliber_guide.md)
- 数据库示例数据：[docs/25_data_samples.md](docs/25_data_samples.md)
- 发布说明：[docs/19_v1_release.md](docs/19_v1_release.md)

## 当前技术栈

- Python 3.12
- FastAPI + Uvicorn
- SQLite
- Pandas / NumPy（P2/P3 使用）
- 原生 HTML / CSS / JavaScript
- Pytest + Playwright
- Apache ECharts（P6 引入）

## 快速启动

```powershell
cd C:\Users\1\Desktop\kanban\mist-tea

# 1. 安装依赖（国内网络可使用阿里云镜像）
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt `
  --index-url https://mirrors.aliyun.com/pypi/simple/ `
  --trusted-host mirrors.aliyun.com

# 2. 初始化数据库
.\scripts\init_db.cmd

# 3. 启动服务
.\scripts\run_dev.cmd
```

浏览器打开 <http://127.0.0.1:8000>。

API 文档：<http://127.0.0.1:8000/docs>

## 测试

```powershell
# 单元/接口测试
.\scripts\test.cmd

# 浏览器测试（需先启动服务）
.\scripts\test_e2e.cmd
```

## 当前 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/health` | 服务、SQLite 完整性、schema 版本、外键状态 |
| GET | `/api/v1/meta/data-freshness` | 数据状态、订单数、模拟期间 |
| GET | `/api/v1/meta/filters` | 筛选器选项（P2 仅返回所有权类型） |
| GET | `/api/v1/meta/kpis` | KPI 字典（P4 接入，21 项） |

业务 API（P5，均支持统一筛选与分页/排序）：

`/overview`、`/regions`、`/branches`、`/stores`、`/products`、`/channels`、`/customers`、`/marketing`、`/finance`、`/budgets`。完整文档见 <http://127.0.0.1:8000/docs>。

## 数据库

```powershell
# 初始化 / 更新 schema
.\scripts\init_db.cmd

# 结构检查（表、视图、触发器、索引、外键、质量视图）
.\scripts\check_schema.cmd

# 生成 18 万笔模拟订单并校验
.\scripts\generate_data.cmd
```

- 数据字典：[docs/04_database_dictionary.md](docs/04_database_dictionary.md)
- ER 图：[docs/05_er_diagram.md](docs/05_er_diagram.md)
- P3 数据报告：[docs/10_p3_data_report.md](docs/10_p3_data_report.md)
- P3 验收：[docs/06_p3_acceptance.md](docs/06_p3_acceptance.md)
- P4 指标结果：[docs/12_p4_metrics.md](docs/12_p4_metrics.md)
- P4 指标设计：[docs/13_p4_metrics_design.md](docs/13_p4_metrics_design.md)
- P4 验收：[docs/14_p4_acceptance.md](docs/14_p4_acceptance.md)
- P5 验收：[docs/15_p5_acceptance.md](docs/15_p5_acceptance.md)
- P6 总览页：[docs/16_p6_overview.md](docs/16_p6_overview.md)
- P6 区域页：[docs/17_p6_regions.md](docs/17_p6_regions.md)
- P6 其余页面：[docs/18_p6_pages.md](docs/18_p6_pages.md)

## 目录

```text
mist-tea/
├─ backend/app/          FastAPI 应用、数据库、SQL、Schema
├─ backend/etl/          数据生成与校验（P3）
├─ frontend/             原生前端与设计 tokens
├─ data/                 SQLite 文件（gitignore）
├─ tests/                Pytest 与 Playwright
├─ scripts/              Windows 开发脚本
├─ docs/                 环境、架构、数据库、路线图、截图
└─ AGENTS.md             项目开发规则
```

## 重要说明

- 所有数据均为模拟数据，不代表任何真实品牌或门店。
- 直营与加盟采用不同核算口径；加盟店零售额不是品牌营业收入。
- 当前页面状态来自 API，未生成的数据显示“未生成”或“—”。

## 外部参考

工作区根目录的 `index1.html` 是 UI 视觉参考，**不参与本系统运行，也未修改**。
