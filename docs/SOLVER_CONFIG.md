# VRP求解器配置说明

## 概述

TransferRoute Solver 使用 Google OR-Tools 作为底层求解引擎，支持多种求解策略和参数配置。

## 求解策略

### 1. 首次解策略 (First Solution Strategy)

确定初始解的构建方式，影响求解速度和初始解质量：

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| PARALLEL_CHEAPEST_INSERTION | 并行最便宜插入 | 通用场景，默认推荐 |
| GREEDY_DESCENT | 贪心下降 | 快速得到可行解 |
| GUIDED_LOCAL_SEARCH | 引导局部搜索 | 平衡速度与质量 |
| PATH_CHEAPEST_ARC | 最短路径优先 | 路径长度优先 |
| PATH_MOST_CONSTRAINED_ARC | 最受限弧优先 | 约束密集问题 |
| EVALUATOR_STRATEGY | 自定义评估器 | 需要自定义评估逻辑 |

### 2. 元启发式算法 (Metaheuristic)

用于在合理时间内找到更优解：

| 算法 | 说明 | 特点 |
|------|------|------|
| GREEDY_DESCENT | 贪心下降 | 快速但可能陷入局部最优 |
| GUIDED_LOCAL_SEARCH | 引导局部搜索 | 平衡探索与利用，推荐 |
| TABU_SEARCH | 禁忌搜索 | 跳出局部最优能力强 |
| AUTOMATIC | 自动选择 | OR-Tools自动选择最佳算法 |

### 3. 时间限制

- 默认时间限制：60秒
- 建议范围：1-600秒
- 时间限制过短可能导致求解不充分
- 大规模问题建议设置120秒以上

### 4. 并行搜索

启用并行搜索可加速求解，但可能影响解的质量：
- 小规模问题（<20请求）：建议关闭并行
- 中等规模（20-50请求）：建议启用
- 大规模问题（>50请求）：强烈建议启用

## 参数配置示例

### 快速求解（默认配置）

```python
config = SolverConfig(
    time_limit=60,
    iterations=1000,
    parallel_search=True,
    metaheuristic="GREEDY_DESCENT"
)
```

### 高质量求解

```python
config = SolverConfig(
    time_limit=300,
    iterations=5000,
    parallel_search=True,
    metaheuristic="GUIDED_LOCAL_SEARCH"
)
```

### 紧急调度（快速响应）

```python
config = SolverConfig(
    time_limit=10,
    iterations=100,
    parallel_search=True,
    metaheuristic="GREEDY_DESCENT"
)
```

## 命令行使用

```bash
# 默认配置求解
python -m src.cli --input data/sample_transfers.csv --drivers data/sample_drivers.csv --vehicles data/sample_vehicles.csv --hospitals data/sample_hospitals.csv

# 自定义时间限制
python -m src.cli --input data/sample_transfers.csv --drivers data/sample_drivers.csv --vehicles data/sample_vehicles.csv --hospitals data/sample_hospitals.csv --time-limit 120

# 使用指定元启发式算法
python -m src.cli --input data/sample_transfers.csv --drivers data/sample_drivers.csv --vehicles data/sample_vehicles.csv --hospitals data/sample_hospitals.csv --metaheuristic GUIDED_LOCAL_SEARCH

# 对比多种策略
python -m src.cli --input data/sample_transfers.csv --drivers data/sample_drivers.csv --vehicles data/sample_vehicles.csv --hospitals data/sample_hospitals.csv --compare-strategies
```

## 求解质量评估

### 目标值 (Objective Value)

OR-Tools优化的目标值越小表示总行驶距离/时间越优。

### 评估指标

- **总距离**：所有车辆行驶距离总和（km）
- **总时间**：所有车辆行驶时间总和（分钟）
- **空驶率**：无患者乘坐的行驶距离占比（%）
- **准时率**：按时到达患者预约地点的比例（%）

### 解的质量等级

| 等级 | 目标值范围 | 说明 |
|------|------------|------|
| 优秀 | < 1.1 * 最优下界 | 接近最优解 |
| 良好 | 1.1 - 1.3 * 最优下界 | 可接受的近似解 |
| 一般 | 1.3 - 1.5 * 最优下界 | 基本可用 |
| 较差 | > 1.5 * 最优下界 | 建议调整参数或时间限制 |

## 性能基准

基于标准测试场景的性能参考：

| 场景 | 请求数 | 车辆数 | 预期时间 | 推荐时间限制 |
|------|--------|--------|----------|--------------|
| 小规模 | 10 | 5 | < 1秒 | 5秒 |
| 中等 | 30 | 8 | < 10秒 | 60秒 |
| 大规模 | 50 | 12 | < 60秒 | 300秒 |
| 紧急优先 | 20 | 6 | < 15秒 | 60秒 |
| 停车位受限 | 20 | 5 | < 15秒 | 60秒 |

## 故障排除

### 求解超时

- 增加时间限制 `--time-limit`
- 减少请求数量（分批处理）
- 使用更快的元启发式算法 `GREEDY_DESCENT`

### 无解情况

- 检查数据一致性（时间窗、车辆数、司机班次）
- 放宽约束条件
- 增加车辆或司机数量

### 解质量差

- 增加时间限制
- 使用 `GUIDED_LOCAL_SEARCH` 或 `TABU_SEARCH`
- 增加并行搜索 `parallel_search=True`

## 相关文档

- [架构设计文档](ARCHITECTURE.md)
- [算法说明](../ALGORITHM.md)