# TransferRoute Solver

转诊车辆调度优化器 — 用约束求解器（OR-Tools）实现医共体转诊患者车辆接送路径优化，考虑患者预约时间窗、医院停车位、司机班次等约束，输出调度表和里程统计。

## 项目背景

在医共体模式下，基层医疗机构向中心医院转诊患者的车辆调度是一个复杂的运筹学问题。传统方式依赖人工排班，效率低且难以考虑多约束。本项目通过 VRP（车辆路径问题）建模和 OR-Tools 求解器，为转诊调度提供智能化解决方案。

## 核心模块

- **数据适配层** (`src/data_adapter.py`)：从 CSV/Excel 读取转诊记录、司机班次、车辆信息、医院停车位状态
- **VRP 求解引擎** (`src/vrp_engine.py`)：使用 OR-Tools 实现约束求解
- **Rich CLI 报告生成器** (`src/reporter.py`)：彩色控制台输出和 HTML 可视化报告

## 技术栈

- Python 3.8+
- OR-Tools（Google 约束求解器）
- Rich（终端美化）
- Pandas（数据处理）

## 目录结构

```
transfer-route-solver/
├── src/
│   ├── __init__.py
│   ├── models.py          # 数据模型定义
│   ├── data_adapter.py    # 数据适配层
│   ├── vrp_engine.py      # VRP求解引擎
│   ├── cli.py             # 命令行入口
│   ├── reporter.py        # 报告生成器
│   ├── config.py          # 配置管理
│   ├── logger.py          # 日志模块
│   ├── exceptions.py      # 异常定义
│   └── i18n.py            # 国际化
├── data/
│   ├── sample_transfers.csv    # 转诊记录示例
│   ├── sample_drivers.csv      # 司机班次示例
│   ├── sample_vehicles.csv     # 车辆信息示例
│   ├── sample_hospitals.csv    # 医院信息示例
│   └── sample_locations.json  # 地点经纬度
├── tests/
│   ├── test_data_adapter.py
│   ├── test_vrp_engine.py
│   ├── test_cli.py
│   └── test_reporter.py
├── requirements.txt
├── README.md
└── buymeacoffee.png
```

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 基本用法

```bash
# 查看帮助
python -m src.cli --help

# 运行调度（使用示例数据）
python -m src.cli \
  --input data/sample_transfers.csv \
  --drivers data/sample_drivers.csv \
  --vehicles data/sample_vehicles.csv \
  --hospitals data/sample_hospitals.csv \
  --output output/routes.json

# 验证数据格式（不求解）
python -m src.cli --dry-run --input data/sample_transfers.csv

# 输出HTML报告
python -m src.cli --format html --output output/report.html \
  --input data/sample_transfers.csv \
  --drivers data/sample_drivers.csv \
  --vehicles data/sample_vehicles.csv \
  --hospitals data/sample_hospitals.csv
```

## 命令行参数说明

| 参数 | 说明 |
|------|------|
| `--input` | 转诊记录 CSV 文件路径 |
| `--drivers` | 司机班次 CSV 文件路径 |
| `--vehicles` | 车辆信息 CSV 文件路径 |
| `--hospitals` | 医院信息 CSV 文件路径 |
| `--output` | 输出文件路径（支持 JSON/CSV） |
| `--format` | 输出格式：`json`、`csv`、`console`、`html` |
| `--verbose` | 开启详细日志 |
| `--dry-run` | 仅验证数据，不求解 |
| `--config` | 指定配置文件路径 |

## 输出格式说明

### JSON 输出

```json
{
  "routes": [
    {
      "driver_id": "D001",
      "vehicle_id": "V001",
      "route": ["P1", "P3", "P5"],
      "total_distance": 45.2,
      "total_time": 120
    }
  ],
  "metrics": {
    "total_distance": 156.8,
    "total_time": 380,
    "empty_driving_rate": 0.12
  }
}
```

### 控制台输出

- 路线汇总（总条数、总距离、总时间、空驶率）
- 司机班次表
- 未分配转诊请求警告

## 算法说明

本项目采用 Google OR-Tools 约束求解器，建模为 VRP（车辆路径问题）变种：

1. **距离约束**：基于 Haversine 公式计算球面距离
2. **时间窗约束**：患者预约时间窗内必须到达
3. **司机班次约束**：司机工作时间限制
4. **停车位约束**：目标医院必须有可用停车位
5. **车辆容量约束**：每辆车载客数限制

## 常见问题

**Q: 无解时怎么办？**
A: 系统会输出部分解并提示未能分配的转诊请求，支持紧急模式（简化约束快速求解）。

**Q: 如何处理大数据量？**
A: 建议分批处理，或调整求解时间限制（`--config` 指定 `time_limit`）。

**Q: 如何调整求解策略？**
A: 可通过 `--config` 指定不同的 `metaheuristic`（GREEDY_DESCENT、GUIDED_LOCAL_SEARCH、TABU_SEARCH）。

**Q: 如何提高求解质量？**
A: 增加 `time_limit`（默认30秒），或使用 GUIDED_LOCAL_SEARCH 元启发式算法。

**Q: 停车位约束如何生效？**
A: 系统根据医院停车位容量和时间窗自动检查，确保车辆有位可停。

## 核心算法说明

本项目采用 Google OR-Tools 约束求解器，建模为 VRP（车辆路径问题）变种：

1. **距离约束**：基于 Haversine 公式计算球面距离
2. **时间窗约束**：患者预约时间窗内必须到达
3. **司机班次约束**：司机工作时间限制
4. **停车位约束**：目标医院必须有可用停车位
5. **车辆容量约束**：每辆车载客数限制

详见 [docs/ALGORITHM.md](docs/ALGORITHM.md)。

## 架构设计

项目采用模块化设计，各模块职责清晰：

- **数据适配层**：负责从多种数据源读取转诊记录、司机班次、车辆信息和医院信息
- **VRP求解引擎**：基于 OR-Tools 实现约束求解，支持多种约束条件
- **CLI入口**：基于 Rich 的命令行界面，支持多种输出格式
- **报告生成器**：支持控制台彩色输出和 HTML 可视化报告

详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 依赖说明

| 依赖 | 版本 | 说明 |
|------|------|------|
| or-tools | >=9.0 | Google 约束求解器 |
| rich | >=13.0 | 终端美化输出 |
| pandas | >=2.0 | 数据处理 |
| pytest | >=7.0 | 单元测试框架 |

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |