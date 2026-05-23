# TransferRoute Solver - 算法说明文档

## 1. 问题建模

本项目将转诊车辆调度问题建模为**带时间窗的车辆路径问题（VRPTW，Vehicle Routing Problem with Time Windows）**，是经典的运筹学问题。

### 1.1 问题的数学表述

- **地点集合**：N = {0, 1, 2, ..., n}，其中 0 表示中心 depot
- **车辆集合**：V = {v1, v2, ..., vm}
- **请求集合**：R = {r1, r2, ..., rk}，每个请求包含取货点和送货点

### 1.2 约束条件

1. **时间窗约束**：每个请求ri必须在[earliesti, latesti]时间窗内完成
2. **车辆容量约束**：每辆车载客数不超过容量上限
3. **司机班次约束**：司机工作时间必须在班次范围内
4. **停车位约束**：目标医院在指定时间必须有可用停车位
5. **最大驾驶时长**：司机连续驾驶时间不超过最大限制

### 1.3 优化目标

- **主要目标**：最小化总行驶距离
- **次要目标**：最小化总行驶时间、最大化车辆利用率

## 2. 距离计算

### 2.1 Haversine 公式

用于计算两点间的球面距离：

```
a = sin²(Δlat/2) + cos(lat1) × cos(lat2) × sin²(Δlon/2)
c = 2 × atan2(√a, √(1-a))
d = R × c
```

其中：
- lat1, lat2：两个地点的纬度（弧度）
- Δlat, Δlon：经纬度差
- R：地球半径（6371 km）

### 2.2 时间矩阵

基于距离和平均速度计算时间：

```
time_ij = distance_ij / avg_speed
```

默认平均速度：40 km/h

## 3. OR-Tools 求解器

本项目使用 Google OR-Tools 中的 **RoutingModel** 进行求解。

### 3.1 模型构建

```python
routing = pywrapcp.RoutingModel(index_manager)
routing.SetVehicleFlexibilityIndices(vehicles)
routing.SetAmsterdamPseudoRelicPowerOfVectorBundleModification(True)
```

### 3.2 约束添加

#### 距离维度
```python
routing.AddDimension(
    distance_dimension_name,
    0,  # slack maximum
    max_distance,  # vehicle maximum
    True,  # fix start cumul to zero
    distance_dimension_name
)
```

#### 时间窗维度
```python
routing.AddDimension(
    time_dimension_name,
    max_waiting_time,
    max_time,
    False,  # don't fix start cumul to zero
    time_dimension_name
)
```

### 3.3 求解策略

#### 3.3.1 贪心策略（GREEDY_DESCENT）

快速但可能陷入局部最优：
```python
routing.solver().AppendStrategy(pywrapcp.RoutingModel.GREEDY_DESCENT, True)
```

#### 3.3.2 引导局部搜索（GLS）

更好的解质量：
```python
routing.solver().AppendStrategy(pywrapcp.RoutingModel.GUIDED_LOCAL_SEARCH, True)
```

#### 3.3.3 禁忌搜索（TABU_SEARCH）

避免重复访问：
```python
routing.solver().AppendStrategy(pywrapcp.RoutingModel.TABU_SEARCH, True)
```

### 3.4 参数配置

| 参数 | 默认值 | 说明 |
|------|--------|------|
| time_limit | 30秒 | 求解时间上限 |
| metaheuristic | GREEDY_DESCENT | 元启发式算法 |
| parallel_search | False | 是否并行搜索 |

## 4. 停车场约束处理

### 4.1 停车位可用性检查

```python
def check_parking_availability(hospital_id, arrival_time, parking_capacity):
    """检查指定时间是否有可用停车位"""
    # 获取时间对应的停车位状态
    available = parking_status.get(hospital_id, {}).get(arrival_time, 0)
    return available > 0
```

### 4.2 惩罚机制

当停车位不可用时，通过惩罚函数阻止该路线：

```python
if not check_parking_availability(hospital_id, arrival_time, capacity):
    penalty += large_value
```

## 5. 紧急模式

当正常求解失败时，启用紧急模式简化约束：

```python
emergency_config = {
    "time_limit": 30,
    "metaheuristic": "GREEDY_DESCENT",
    "relax_time_windows": True,
    "relax_shift_constraints": True,
    "ignore_parking": True,
    "vehicle_capacity_multiplier": 1.5,
}
```

## 6. 性能基准

### 6.1 小规模场景（10请求）

- 期望时间：<1秒
- 车辆数：5
- 求解策略：GREEDY_DESCENT

### 6.2 中等规模场景（30请求）

- 期望时间：<10秒
- 车辆数：8
- 求解策略：GUIDED_LOCAL_SEARCH

### 6.3 大规模场景（50请求）

- 期望时间：<60秒
- 车辆数：12
- 求解策略：GUIDED_LOCAL_SEARCH 或 TABU_SEARCH

## 7. 相关文档

- [ARCHITECTURE.md](ARCHITECTURE.md) - 架构设计文档
- [README.md](../README.md) - 项目说明文档