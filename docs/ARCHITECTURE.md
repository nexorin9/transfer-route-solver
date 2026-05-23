# TransferRoute Solver - 架构设计文档

## 1. 系统概述

TransferRoute Solver 是一款面向医共体的转诊车辆调度优化工具，通过运筹学方法（VRP车辆路径问题）为转诊患者接送提供最优调度方案。

## 2. 核心模块

### 2.1 数据适配层 (`src/data_adapter.py`)

负责从多种数据源读取业务数据：

- `read_transfer_requests_csv()` / `read_transfer_requests_json()`：读取转诊记录
- `read_drivers_csv()`：读取司机班次
- `read_vehicles_csv()`：读取车辆信息
- `read_hospitals_csv()`：读取医院信息（含停车位状态）

**数据验证**：所有数据在读取时进行格式验证，确保必填字段完整。

### 2.2 距离矩阵生成器 (`src/distance_matrix.py`)

根据地点经纬度计算距离矩阵：

- `DistanceMatrixGenerator` 类管理所有地点
- `haversine_distance()` 计算球面距离
- `build_distance_matrix()` 生成距离矩阵
- `build_time_matrix()` 生成时间矩阵（基于平均速度）

### 2.3 VRP求解引擎 (`src/vrp_engine.py`)

核心求解模块，基于 OR-Tools：

- `TransferVRPSolver` 类：主求解器
- `build_model()`：构建 VRP 模型
- `add_distance_dimension()`：添加距离约束
- `add_time_dimension()`：添加时间窗约束
- `add_driver_shift_constraint()`：添加司机班次约束
- `add_parking_constraint()`：添加停车位约束
- `solve()`：执行求解
- `parse_solution()`：解析结果

### 2.4 CLI入口 (`src/cli.py`)

命令行入口模块，提供用户交互界面：

- `main()`：主入口
- `add_arguments()`：定义命令行参数
- `run()`：主流程编排
- `format_output()`：格式化输出

**输出格式支持**：JSON、CSV、控制台（Rich彩色）、HTML。

### 2.5 报告生成器 (`src/reporter.py`)

- `ConsoleReporter`：Rich 彩色控制台报告
- `HTMLReporter`：HTML 可视化报告
- 统计指标计算：总距离、总时间、空驶率、司机利用率、准时率等

### 2.6 异常处理 (`src/exceptions.py`)

- 自定义异常类：`TransferRouteException` 及子类
- 降级策略：部分解输出、紧急模式
- 恢复建议生成

### 2.7 国际化 (`src/i18n.py`)

- 错误消息字典（中英文）
- 警告消息字典
- 提示消息字典
- `get_error_message()`、`format_validation_errors()` 等工具函数

## 3. 数据模型 (`src/models.py`)

核心数据类：

- `Patient`：患者信息
- `TransferRequest`：转诊请求（含时间窗）
- `Driver`：司机信息（含班次）
- `Vehicle`：车辆信息
- `Hospital`：医院信息（含停车位）
- `RouteSolution`：路线解决方案

## 4. 配置管理 (`src/config.py`)

- `Config` 类统一管理配置
- 支持从 JSON 文件或环境变量加载
- 求解器参数：时间限制、元启发式算法等

## 5. 日志模块 (`src/logger.py`)

- 分级日志：DEBUG、INFO、WARNING、ERROR
- 日志输出到文件和控制台
- 可通过 `--verbose` 开启详细日志

## 6. 目录结构

```
transfer-route-solver/
├── src/
│   ├── __init__.py
│   ├── models.py          # 数据模型
│   ├── data_adapter.py    # 数据适配层
│   ├── distance_matrix.py # 距离矩阵
│   ├── vrp_engine.py      # VRP求解引擎
│   ├── cli.py             # CLI入口
│   ├── reporter.py        # 报告生成器
│   ├── config.py          # 配置管理
│   ├── logger.py          # 日志模块
│   ├── exceptions.py      # 异常处理
│   └── i18n.py            # 国际化
├── tests/                 # 测试代码
├── data/                  # 示例数据
├── scripts/               # 工具脚本
│   ├── generate_sample_data.py
│   └── benchmark.py
├── docs/                 # 技术文档
│   ├── ARCHITECTURE.md
│   └── ALGORITHM.md
└── requirements.txt
```

## 7. 扩展性设计

- **数据源适配**：可通过继承和实现新数据适配器支持新数据源
- **约束扩展**：VRP求解引擎支持添加新约束类型
- **输出格式扩展**：可实现新的 Reporter 类支持新输出格式
- **求解策略**：支持切换不同元启发式算法

## 8. 性能优化

- **距离矩阵缓存**：避免重复计算
- **搜索策略**：支持多种元启发式算法
- **时间限制**：可配置求解时间上限
- **并行搜索**：支持多线程并行求解

## 9. 错误处理

- **优雅降级**：部分解输出
- **紧急模式**：简化约束快速求解
- **详细日志**：便于问题定位
- **恢复建议**：提供问题解决提示

## 10. 相关文档

- [ALGORITHM.md](ALGORITHM.md) - 算法说明文档
- [README.md](../README.md) - 项目说明文档