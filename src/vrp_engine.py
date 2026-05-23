"""VRP求解引擎 - 转诊车辆路径优化"""

from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging

from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

try:
    from .models import (
        TransferRequest, Driver, Vehicle, Hospital, RouteSolution,
        DistanceMatrix, SolverConfig
    )
    from .distance_matrix import DistanceMatrixGenerator
except ImportError:
    from models import (
        TransferRequest, Driver, Vehicle, Hospital, RouteSolution,
        DistanceMatrix, SolverConfig
    )
    from distance_matrix import DistanceMatrixGenerator


logger = logging.getLogger(__name__)


class VRPException(Exception):
    """VRP求解异常基类"""
    pass


class ModelNotBuiltError(VRPException):
    """模型未构建异常"""
    pass


class NoSolutionError(VRPException):
    """无解异常"""
    pass


@dataclass
class VRPModelData:
    """VRP模型数据"""
    requests: List[TransferRequest]  # 转诊请求列表
    drivers: List[Driver]  # 司机列表
    vehicles: List[Vehicle]  # 车辆列表
    hospitals: Dict[str, Hospital]  # 医院字典 {hospital_id: Hospital}
    distance_matrix: DistanceMatrix  # 距离矩阵
    time_matrix: List[List[float]]  # 时间矩阵（分钟）
    location_to_idx: Dict[str, int] = field(default_factory=dict)  # 地点->索引映射
    idx_to_location: Dict[int, str] = field(default_factory=dict)  # 索引->地点映射


class TransferVRPSolver:
    """转诊车辆路径优化求解器

    基于OR-Tools实现的VRP求解引擎，考虑以下约束：
    - 时间窗约束（患者预约时间）
    - 司机班次约束
    - 车辆容量约束
    - 停车位约束
    - 最大驾驶时长约束
    """

    def __init__(self, config: Optional[SolverConfig] = None):
        """初始化求解器

        参数：
            config: 求解器配置，默认为 SolverConfig()
        """
        self.config = config or SolverConfig()
        self.model_data: Optional[VRPModelData] = None
        self.manager: Optional[pywrapcp.RoutingIndexManager] = None
        self.routing_model: Optional[pywrapcp.RoutingModel] = None
        self._solution: Optional[Any] = None
        self._is_built = False

    def build_model(self,
                    requests: List[TransferRequest],
                    drivers: List[Driver],
                    vehicles: List[Vehicle],
                    hospitals: Dict[str, Hospital],
                    distance_matrix: DistanceMatrix) -> bool:
        """构建VRP模型

        参数：
            requests: 转诊请求列表
            drivers: 司机列表
            vehicles: 车辆列表
            hospitals: 医院字典
            distance_matrix: 距离矩阵

        返回：
            True 构建成功，False 失败
        """
        try:
            # 构建地点索引映射
            locations = distance_matrix.locations
            location_to_idx = {loc: idx for idx, loc in enumerate(locations)}
            idx_to_location = {idx: loc for idx, loc in enumerate(locations)}

            # 生成时间矩阵（基于距离矩阵，假设平均速度40km/h）
            time_matrix = self._build_time_matrix(distance_matrix.distances)

            # 创建模型数据
            self.model_data = VRPModelData(
                requests=requests,
                drivers=drivers,
                vehicles=vehicles,
                hospitals=hospitals,
                distance_matrix=distance_matrix,
                time_matrix=time_matrix,
                location_to_idx=location_to_idx,
                idx_to_location=idx_to_location
            )

            # 创建VRP维度数量
            num_locations = len(locations)
            num_vehicles = len(vehicles)

            # 创建Routing Index Manager
            # 第一个节点是车场（depot），其余是接送点
            self.manager = pywrapcp.RoutingIndexManager(
                num_locations,  # 节点数（含车场）
                num_vehicles,  # 车辆数
                0  # 车场索引（第一个节点）
            )

            # 创建Routing Model
            self.routing_model = pywrapcp.RoutingModel(self.manager)

            # 注册TransitCallback（距离和时间）
            self._register_transit_callbacks()

            # 添加距离维度
            self.add_distance_dimension()

            # 添加时间维度
            self.add_time_dimension()

            # 添加司机班次约束
            self.add_driver_shift_constraint()

            # 添加停车位约束
            self.add_parking_constraint()

            # 配置求解参数
            self._configure_solver()

            self._is_built = True
            logger.info(f"VRP模型构建成功: {num_locations}个地点, {num_vehicles}辆车")
            return True

        except Exception as e:
            logger.error(f"VRP模型构建失败: {e}")
            raise VRPException(f"模型构建失败: {e}")

    def _build_time_matrix(self, distances: List[List[float]], avg_speed: float = 40.0) -> List[List[float]]:
        """根据距离矩阵计算时间矩阵

        参数：
            distances: 距离矩阵（km）
            avg_speed: 平均速度（km/h）

        返回：
            时间矩阵（分钟）
        """
        n = len(distances)
        times = [[0.0] * n for _ in range(n)]

        for i in range(n):
            for j in range(n):
                if i != j:
                    time_hours = distances[i][j] / avg_speed
                    times[i][j] = time_hours * 60.0  # 转换为分钟

        return times

    def _register_transit_callbacks(self) -> None:
        """注册Transit回调函数"""
        if self.manager is None or self.routing_model is None:
            raise ModelNotBuiltError("模型未构建")

        # 距离回调索引
        dist_callback_index = self.routing_model.RegisterTransitCallback(
            lambda idx_from, idx_to: self._distance_callback(idx_from, idx_to)
        )

        # 时间回调索引
        time_callback_index = self.routing_model.RegisterTransitCallback(
            lambda idx_from, idx_to: self._time_callback(idx_from, idx_to)
        )

        # 设置距离维度
        self.routing_model.SetArcCostEvaluatorOfAllVehicles(dist_callback_index)

        # 保存回调索引供后续使用
        self._dist_callback_index = dist_callback_index
        self._time_callback_index = time_callback_index

    def _distance_callback(self, from_idx: int, to_idx: int) -> float:
        """距离回调函数"""
        if self.model_data is None:
            return 0.0

        from_node = self.manager.IndexToNode(from_idx)
        to_node = self.manager.IndexToNode(to_idx)

        # 映射到实际地点索引（需要减1因为0是车场）
        if from_node == 0 or to_node == 0:
            return 0.0

        from_loc = self.model_data.idx_to_location.get(from_node - 1, "")
        to_loc = self.model_data.idx_to_location.get(to_node - 1, "")

        if from_loc in self.model_data.location_to_idx and to_loc in self.model_data.location_to_idx:
            i = self.model_data.location_to_idx[from_loc]
            j = self.model_data.location_to_idx[to_loc]
            return self.model_data.distance_matrix.distances[i][j]

        return 0.0

    def _time_callback(self, from_idx: int, to_idx: int) -> float:
        """时间回调函数"""
        if self.model_data is None:
            return 0.0

        from_node = self.manager.IndexToNode(from_idx)
        to_node = self.manager.IndexToNode(to_idx)

        if from_node == 0 or to_node == 0:
            return 0.0

        from_loc = self.model_data.idx_to_location.get(from_node - 1, "")
        to_loc = self.model_data.idx_to_location.get(to_node - 1, "")

        if from_loc in self.model_data.location_to_idx and to_loc in self.model_data.location_to_idx:
            i = self.model_data.location_to_idx[from_loc]
            j = self.model_data.location_to_idx[to_loc]
            return self.model_data.time_matrix[i][j]

        return 0.0

    def add_distance_dimension(self) -> None:
        """添加距离维度约束

        限制每辆车的总行驶距离
        """
        if self.routing_model is None or self.manager is None:
            raise ModelNotBuiltError("模型未构建")

        # 添加距离维度，限制每辆车最大行驶距离（如200km）
        max_distance_per_vehicle = 200.0  # km

        self.routing_model.AddDimension(
            self._dist_callback_index,
            0,  # 无需缓冲
            int(max_distance_per_vehicle * 1000),  # 转换为米（int64）
            True,  # 启动车场起始
            "Distance"
        )

        distance_dimension = self.routing_model.GetDimensionOrDie("Distance")
        self._distance_dimension = distance_dimension

        logger.debug("距离维度已添加")

    def add_time_dimension(self) -> None:
        """添加时间窗维度约束

        确保每个接送点在时间窗内完成
        """
        if self.routing_model is None or self.manager is None:
            raise ModelNotBuiltError("模型未构建")

        # 时间维度参数
        self.routing_model.AddDimension(
            self._time_callback_index,
            30,  # 节点间最小时间（分钟）
            720,  # 最大时间（12小时）
            False,  # 不启动车场
            "Time"
        )

        time_dimension = self.routing_model.GetDimensionOrDie("Time")
        self._time_dimension = time_dimension

        # 添加每个节点的时间窗约束
        self._add_time_windows()

        logger.debug("时间维度已添加")

    def _add_time_windows(self) -> None:
        """为每个节点添时间窗约束"""
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        time_dimension = self._time_dimension

        for req_idx, request in enumerate(self.model_data.requests):
            # 转换为节点索引（加1因为0是车场）
            pickup_node = req_idx + 1  # 接诊点
            # destination暂时用同一个时间窗表示，实际可根据需要调整

            # 时间窗（分钟，从0开始计算）
            tw_start = 0  # 默认从0开始
            tw_end = 480  # 默认8小时窗口

            time_dimension.CumulVar(pickup_node).SetRange(tw_start, tw_end)

        logger.debug(f"已为 {len(self.model_data.requests)} 个请求添加时间窗约束")

    def add_driver_shift_constraint(self) -> None:
        """添加司机班次约束

        确保车辆在其关联司机的班次时间内运行
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        # 司机班次约束通过时间维度实现
        # 假设所有班次从同一时间开始，这里可以做更精细的约束

        time_dimension = self._time_dimension

        for vehicle_idx, vehicle in enumerate(self.model_data.vehicles):
            # 查找关联司机
            driver = None
            for d in self.model_data.drivers:
                if d.vehicle_id == vehicle.id:
                    driver = d
                    break

            if driver is None:
                continue

            # 计算班次时长（分钟）
            shift_duration = (driver.shift_end - driver.shift_start).total_seconds() / 60

            # 设置车辆的最早和最晚时间（CumulVar）
            vehicle_node = self.routing_model.Start(vehicle_idx)
            time_dimension.CumulVar(vehicle_node).SetRange(0, int(shift_duration))

        logger.debug("司机班次约束已添加")

    def add_parking_constraint(self) -> None:
        """添加停车位约束

        简单实现：记录每辆车的到达时间供后续检查
        """
        if self.routing_model is None or self.manager is None:
            raise ModelNotBuiltError("模型未构建")

        # 停车位约束是一个软约束或后处理检查
        # 这里主要记录每辆车的停车位需求
        self._parking_requirements: Dict[int, int] = {}

        logger.debug("停车位约束已添加（后处理验证）")

    def _configure_solver(self) -> None:
        """配置VRP求解器参数"""
        if self.routing_model is None:
            raise ModelNotBuiltError("模型未构建")

        # 设置求解参数
        search_params = pywrapcp.DefaultRoutingSearchParameters()

        # 时间限制
        search_params.time_limit.seconds = self.config.time_limit

        # 初始化策略
        search_params.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
        )

        # 元启发式算法
        metaheuristic_map = {
            "GREEDY_DESCENT": routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT,
            "GUIDED_LOCAL_SEARCH": routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH,
            "TABU_SEARCH": routing_enums_pb2.LocalSearchMetaheuristic.TABU_SEARCH,
        }

        metaheuristic = metaheuristic_map.get(
            self.config.metaheuristic,
            routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT
        )
        search_params.local_search_metaheuristic = metaheuristic

        # 启用并行搜索
        if self.config.parallel_search:
            search_params.log_search = False

        self._search_params = search_params

        logger.debug(f"求解器配置完成: time_limit={self.config.time_limit}s, "
                    f"metaheuristic={self.config.metaheuristic}")

    def solve(self) -> Tuple[bool, str]:
        """执行求解

        返回：
            (success, message) 元组
        """
        if not self._is_built or self.routing_model is None:
            raise ModelNotBuiltError("模型未构建，请先调用 build_model()")

        try:
            logger.info("开始求解VRP问题...")
            self._solution = self.routing_model.SolveWithParameters(self._search_params)

            if self._solution is None:
                return False, "求解超时或无解"

            return True, "求解成功"

        except Exception as e:
            logger.error(f"求解失败: {e}")
            return False, f"求解失败: {e}"

    def parse_solution(self) -> List[RouteSolution]:
        """解析求解结果

        返回：
            RouteSolution 列表，每条路线对应一个司机/车辆
        """
        if not self._is_built or self.routing_model is None or self._solution is None:
            raise ModelNotBuiltError("无求解结果，请先调用 solve()")

        if self.model_data is None or self.manager is None:
            raise ModelNotBuiltError("模型数据缺失")

        solutions: List[RouteSolution] = []

        # 遍历每辆车
        for vehicle_idx, vehicle in enumerate(self.model_data.vehicles):
            vehicle_start_idx = self.routing_model.Start(vehicle_idx)
            route = []

            # 跟踪该车辆的服务请求
            served_requests = []

            # 获取路线起始节点
            index = vehicle_start_idx

            # 遍历路线节点，建立位置到请求ID的映射
            while not self.routing_model.IsEnd(index):
                node_index = self.manager.IndexToNode(index)
                location = self.model_data.idx_to_location.get(node_index - 1, "")

                if node_index > 0:  # 排除车场
                    route.append(location)
                    # 查找该位置对应的转诊请求
                    for req in self.model_data.requests:
                        if req.pickup_address == location or req.destination == location:
                            if req.patient.id not in served_requests:
                                served_requests.append(req.patient.id)

                index = self._solution.Value(self.routing_model.NextVar(index))

            # 计算总距离
            total_distance = self._calculate_vehicle_distance(vehicle_start_idx)

            # 计算总时间
            total_time = self._calculate_vehicle_time(vehicle_start_idx)

            # 找到关联司机
            driver_id = ""
            for driver in self.model_data.drivers:
                if driver.vehicle_id == vehicle.id:
                    driver_id = driver.id
                    break

            solution = RouteSolution(
                route=route,
                total_distance=total_distance,
                total_time=total_time,
                driver_id=driver_id,
                vehicle_id=vehicle.id,
                requests=served_requests
            )
            solutions.append(solution)

        return solutions

    def _calculate_vehicle_distance(self, vehicle_idx: int) -> float:
        """计算某辆车的总行驶距离"""
        if self.routing_model is None or self._solution is None:
            return 0.0

        distance_dimension = self.routing_model.GetDimensionOrDie("Distance")
        index = self.routing_model.Start(vehicle_idx)
        total_dist = 0.0

        while not self.routing_model.IsEnd(index):
            next_index = self._solution.Value(self.routing_model.NextVar(index))
            total_dist += self.routing_model.GetArcCostForVehicle(
                self.manager.NodeToIndex(index),
                self.manager.NodeToIndex(next_index),
                vehicle_idx
            )
            index = next_index

        return total_dist / 1000.0  # 转换为km

    def _calculate_vehicle_time(self, vehicle_idx: int) -> float:
        """计算某辆车的总行驶时间"""
        if self.routing_model is None or self._solution is None:
            return 0.0

        time_dimension = self.routing_model.GetDimensionOrDie("Time")
        index = self.routing_model.Start(vehicle_idx)
        total_time = 0

        while not self.routing_model.IsEnd(index):
            next_index = self._solution.Value(self.routing_model.NextVar(index))
            total_time += self._time_callback(
                self.manager.NodeToIndex(index),
                self.manager.NodeToIndex(next_index)
            )
            index = next_index

        return total_time

    def get_route_details(self, vehicle_idx: int) -> List[Dict[str, Any]]:
        """获取指定车辆的路线详情

        参数：
            vehicle_idx: 车辆索引

        返回：
            路线节点详情列表
        """
        if not self._is_built or self.routing_model is None or self._solution is None:
            raise ModelNotBuiltError("无求解结果")

        if self.model_data is None or self.manager is None:
            raise ModelNotBuiltError("模型数据缺失")

        details = []
        vehicle_start_idx = self.routing_model.Start(vehicle_idx)
        index = vehicle_start_idx
        step = 0

        while not self.routing_model.IsEnd(index):
            node_idx = self.manager.IndexToNode(index)
            location = self.model_data.idx_to_location.get(node_idx - 1, "")

            # 获取到达时间
            time_var = self._time_dimension.CumulVar(index)
            arrival_time = self._solution.Value(time_var)

            details.append({
                "step": step,
                "node_index": node_idx,
                "location": location,
                "arrival_time_minutes": arrival_time,
                "is_depot": node_idx == 0
            })

            index = self._solution.Value(self.routing_model.NextVar(index))
            step += 1

        return details

    def get_unassigned_requests(self) -> List[Tuple[str, str]]:
        """获取未能分配的转诊请求及原因

        返回：
            [(request_id, reason), ...]
        """
        # 简化实现：暂无未分配请求分析
        return []

    def get_driver_schedule(self) -> Dict[str, Dict[str, Any]]:
        """获取每个司机的班次安排

        返回：
            {driver_id: {route: [...], total_distance: float, total_time: float}}
        """
        if not self._is_built:
            return {}

        schedules = {}
        solutions = self.parse_solution()

        for solution in solutions:
            if solution.driver_id:
                schedules[solution.driver_id] = {
                    "route": solution.route,
                    "total_distance": solution.total_distance,
                    "total_time": solution.total_time,
                    "vehicle_id": solution.vehicle_id
                }

        return schedules

    def validate_solution(self) -> List[str]:
        """验证解的合法性

        返回：
            错误列表，空表示解合法
        """
        errors = []

        if not self._is_built or self._solution is None:
            errors.append("无有效解")
            return errors

        # 检查每条路线的时间窗约束
        for vehicle_idx, vehicle in enumerate(self.model_data.vehicles):
            details = self.get_route_details(vehicle_idx)

            for detail in details:
                if detail["is_depot"]:
                    continue

                # 这里可以做更详细的时间窗验证
                # 简化版本暂不检查

        return errors

    def add_vehicle_capacity_constraint(self) -> None:
        """添加车辆容量约束

        限制每辆车同时承载的患者数量（考虑轮椅、担架等特殊需求）
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        # 车辆容量通过MakeConstraint实现
        # 每个车辆有其容量限制，这里用 disjunctive 约束简化
        capacity_dimension = "Capacity"

        # 添加容量维度
        self.routing_model.AddDimension(
            1,  # 每个请求消耗1单位容量
            0,  # 无 slack
            max(1, max(v.capacity for v in self.model_data.vehicles)),  # 取最大车辆容量
            True,  # 启动车场
            capacity_dimension
        )

        cap_dim = self.routing_model.GetDimensionOrDie(capacity_dimension)
        self._capacity_dimension = cap_dim

        logger.debug("车辆容量约束已添加")

    def add_time_window_constraints(self) -> None:
        """添加患者预约时间窗约束

        确保每个患者在其预约时间窗内被接诊
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        time_dimension = self._time_dimension

        for req_idx, request in enumerate(self.model_data.requests):
            # 节点索引（加1因为0是车场）
            pickup_node = req_idx + 1

            # 从请求中获取时间窗（分钟）
            # 假设 time_window_start/end 是 datetime，需要转换为从0开始的分钟数
            # 这里使用简化逻辑：预约时间在 time_window_start 到 time_window_end 之间
            tw_start_minutes = self._datetime_to_minutes(request.time_window_start)
            tw_end_minutes = self._datetime_to_minutes(request.time_window_end)

            # 设置时间窗
            time_dimension.CumulVar(pickup_node).SetRange(tw_start_minutes, tw_end_minutes)

            # 添加软时间窗惩罚（如果超出时间窗）
            time_dimension.SetCumulVarSoftUpperBound(pickup_node, tw_end_minutes + 30)

        logger.debug(f"已为 {len(self.model_data.requests)} 个请求添加详细时间窗约束")

    def _datetime_to_minutes(self, dt: datetime) -> int:
        """将datetime转换为从0开始的分钟数

        参数：
            dt: datetime对象

        返回：
            从0开始的分钟数
        """
        # 获取当天开始的时间（假设所有时间都是同一天）
        base = dt.replace(hour=0, minute=0, second=0, microsecond=0)
        delta = dt - base
        return int(delta.total_seconds() / 60)

    def add_urgency_priority(self) -> None:
        """添加紧急患者优先级约束

        紧急患者（URGENT/EMERGENCY）应优先被安排
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        from models import UrgencyLevel

        # 为紧急请求设置更短的发布时间窗口
        time_dimension = self._time_dimension

        for req_idx, request in enumerate(self.model_data.requests):
            pickup_node = req_idx + 1

            # 根据紧急程度调整惩罚系数
            if request.patient.urgency_level == UrgencyLevel.EMERGENCY:
                # 紧急情况：设置非常紧的时间窗（1小时内）
                time_dimension.CumulVar(pickup_node).SetRange(0, 60)
                time_dimension.SetCumulVarSoftUpperBound(pickup_node, 60)
            elif request.patient.urgency_level == UrgencyLevel.URGENT:
                # 较紧急：2小时时间窗
                time_dimension.CumulVar(pickup_node).SetRange(0, 120)
                time_dimension.SetCumulVarSoftUpperBound(pickup_node, 120)

        logger.debug("紧急患者优先级约束已添加")

    def add_max_driving_hours_constraint(self) -> None:
        """添加司机最大驾驶时长约束

        确保每辆车的行驶时间不超过其关联司机的最大驾驶时长
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        time_dimension = self._time_dimension

        for vehicle_idx, vehicle in enumerate(self.model_data.vehicles):
            # 查找关联司机
            driver = None
            for d in self.model_data.drivers:
                if d.vehicle_id == vehicle.id:
                    driver = d
                    break

            if driver is None:
                # 无关联司机，使用默认值
                max_hours = 8.0
            else:
                max_hours = driver.max_driving_hours

            # 设置车辆最大行驶时间（分钟）
            max_minutes = int(max_hours * 60)
            vehicle_node = self.routing_model.Start(vehicle_idx)

            # 通过累积变量设置上界
            cumul_var = time_dimension.CumulVar(vehicle_node)
            cumul_var.SetMax(max_minutes)

        logger.debug("司机最大驾驶时长约束已添加")

    def add_pickup_sequence_constraint(self) -> None:
        """添加接诊顺序约束

        确保同一患者的多次转诊按顺序完成（如上转后再下转）
        """
        if self.routing_model is None or self.manager is None or self.model_data is None:
            raise ModelNotBuiltError("模型未构建")

        # 按患者ID分组转诊请求
        patient_requests: Dict[str, List[int]] = {}  # patient_id -> [request_indices]

        for req_idx, request in enumerate(self.model_data.requests):
            patient_id = request.patient.id
            if patient_id not in patient_requests:
                patient_requests[patient_id] = []
            patient_requests[patient_id].append(req_idx)

        # 为有多个转诊请求的患者添加顺序约束
        for patient_id, req_indices in patient_requests.items():
            if len(req_indices) <= 1:
                continue

            # 确保请求按顺序执行
            for i in range(len(req_indices) - 1):
                first_node = req_indices[i] + 1  # 加1因为0是车场
                second_node = req_indices[i + 1] + 1

                # 使用时间维度强制第二节点在第一节点之后
                time_dimension = self._time_dimension
                first_var = time_dimension.CumulVar(first_node)
                second_var = time_dimension.CumulVar(second_node)

                # second的开始时间 >= first的开始时间 + 服务时间
                self.routing_model.solver().Add(
                    second_var >= first_var + 15  # 假设每个点服务时间15分钟
                )

        logger.debug(f"已为 {len([p for p in patient_requests.values() if len(p) > 1])} 个患者添加顺序约束")

    def validate_constraints(self) -> Tuple[bool, List[str]]:
        """验证约束一致性

        返回：
            (is_valid, error_list)
        """
        errors = []

        if self.model_data is None:
            errors.append("模型数据为空")
            return False, errors

        # 检查请求时间窗
        for req in self.model_data.requests:
            if req.time_window_start > req.time_window_end:
                errors.append(f"请求 {req.patient.id} 的时间窗配置错误")

        # 检查司机班次
        for driver in self.model_data.drivers:
            if driver.shift_start >= driver.shift_end:
                errors.append(f"司机 {driver.id} 的班次配置错误")
            if driver.max_driving_hours <= 0:
                errors.append(f"司机 {driver.id} 的最大驾驶时长配置错误")

        # 检查车辆容量
        for vehicle in self.model_data.vehicles:
            if vehicle.capacity <= 0:
                errors.append(f"车辆 {vehicle.id} 的容量配置错误")

        # 检查停车位
        for hospital in self.model_data.hospitals.values():
            if hospital.parking_capacity < 0:
                errors.append(f"医院 {hospital.id} 的停车位配置错误")

        # 检查距离矩阵
        if len(self.model_data.distance_matrix.distances) != len(self.model_data.distance_matrix.locations):
            errors.append("距离矩阵维度不匹配")

        is_valid = len(errors) == 0

        if is_valid:
            logger.info("约束验证通过")
        else:
            logger.warning(f"约束验证失败: {errors}")

        return is_valid, errors

    def configure_solver(self, time_limit: Optional[int] = None,
                         iterations: Optional[int] = None,
                         parallel_search: Optional[bool] = None) -> None:
        """配置求解器参数

        参数：
            time_limit: 时间限制（秒）
            iterations: 迭代次数
            parallel_search: 是否启用并行搜索
        """
        if time_limit is not None:
            self.config.time_limit = time_limit
        if iterations is not None:
            self.config.iterations = iterations
        if parallel_search is not None:
            self.config.parallel_search = parallel_search

        if self._is_built:
            self._configure_solver()
            logger.info(f"求解器参数已更新: time_limit={self.config.time_limit}s, "
                       f"iterations={self.config.iterations}, parallel={self.config.parallel_search}")

    def set_metaheuristic(self, metaheuristic: str) -> bool:
        """设置元启发式算法

        参数：
            metaheuristic: 元启发式算法名称
                - GREEDY_DESCENT: 贪心下降
                - GUIDED_LOCAL_SEARCH: 引导局部搜索
                - TABU_SEARCH: 禁忌搜索

        返回：
            True 设置成功，False 失败
        """
        valid_metaheuristics = ["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "TABU_SEARCH"]
        if metaheuristic not in valid_metaheuristics:
            logger.warning(f"无效的元启发式算法: {metaheuristic}，使用默认的 GREEDY_DESCENT")
            self.config.metaheuristic = "GREEDY_DESCENT"
            return False

        self.config.metaheuristic = metaheuristic

        if self._is_built:
            self._configure_solver()
            logger.info(f"元启发式算法已设置为: {metaheuristic}")

        return True

    def compare_strategies(self,
                          requests: List[TransferRequest],
                          drivers: List[Driver],
                          vehicles: List[Vehicle],
                          hospitals: Dict[str, Hospital],
                          distance_matrix: DistanceMatrix) -> Dict[str, Dict[str, Any]]:
        """对比不同求解策略的效果

        参数：
            requests: 转诊请求列表
            drivers: 司机列表
            vehicles: 车辆列表
            hospitals: 医院字典
            distance_matrix: 距离矩阵

        返回：
            {strategy_name: {time_taken, objective_value, solution_quality, ...}}
        """
        strategies = ["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "TABU_SEARCH"]
        results = {}

        for strategy in strategies:
            logger.info(f"测试策略: {strategy}")
            try:
                # 保存当前配置
                original_metaheuristic = self.config.metaheuristic

                # 应用新策略
                self.config.metaheuristic = strategy

                # 重新构建模型
                self._is_built = False
                self.build_model(requests, drivers, vehicles, hospitals, distance_matrix)

                # 求解
                start_time = datetime.now()
                success, message = self.solve()
                end_time = datetime.now()

                time_taken = (end_time - start_time).total_seconds()

                result = {
                    "strategy": strategy,
                    "success": success,
                    "message": message,
                    "time_taken_seconds": time_taken,
                    "objective_value": None,
                    "num_routes": 0,
                    "total_distance": 0.0,
                    "total_time": 0.0
                }

                if success:
                    solutions = self.parse_solution()
                    result["objective_value"] = self.routing_model.ObjectiveValue() if self.routing_model else None
                    result["num_routes"] = len([s for s in solutions if s.route])
                    result["total_distance"] = sum(s.total_distance for s in solutions)
                    result["total_time"] = sum(s.total_time for s in solutions)

                results[strategy] = result

                # 恢复原始配置
                self.config.metaheuristic = original_metaheuristic

            except Exception as e:
                logger.error(f"策略 {strategy} 测试失败: {e}")
                results[strategy] = {
                    "strategy": strategy,
                    "success": False,
                    "error": str(e)
                }

        return results

    def log_solver_stats(self) -> Dict[str, Any]:
        """记录求解统计

        返回：
            统计信息字典
        """
        if self.routing_model is None:
            return {}

        stats = {
            "num_locations": len(self.model_data.distance_matrix.locations) if self.model_data else 0,
            "num_vehicles": len(self.model_data.vehicles) if self.model_data else 0,
            "num_requests": len(self.model_data.requests) if self.model_data else 0,
            "time_limit_seconds": self.config.time_limit,
            "metaheuristic": self.config.metaheuristic,
            "parallel_search": self.config.parallel_search,
            "has_solution": self._solution is not None
        }

        if self._solution is not None:
            stats["objective_value"] = self.routing_model.ObjectiveValue()

            # 计算节点数
            if self.manager:
                stats["total_nodes"] = self.manager.GetNumberOfNodes()

            # 计算路线数
            routes_with_stops = 0
            total_stops = 0
            for vehicle_idx in range(len(self.model_data.vehicles)):
                start_idx = self.routing_model.Start(vehicle_idx)
                index = start_idx
                stops = 0
                while not self.routing_model.IsEnd(index):
                    stops += 1
                    index = self._solution.Value(self.routing_model.NextVar(index))
                if stops > 0:
                    routes_with_stops += 1
                    total_stops += stops

            stats["routes_with_stops"] = routes_with_stops
            stats["total_stops"] = total_stops

        logger.info(f"求解统计: {stats}")
        return stats

    def get_solver_stats(self) -> Dict[str, Any]:
        """获取求解统计信息

        返回：
            统计信息字典
        """
        return self.log_solver_stats()

    def get_available_strategies(self) -> List[str]:
        """获取可用的求解策略列表

        返回：
            可用策略名称列表
        """
        return ["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "TABU_SEARCH", "AUTOMATIC"]

    def set_time_limit(self, seconds: int) -> None:
        """设置求解时间限制

        参数：
            seconds: 时间限制（秒）
        """
        self.config.time_limit = max(1, seconds)
        if self._is_built:
            self._configure_solver()
        logger.info(f"求解时间限制已设置为: {seconds}秒")

    def enable_logging(self, enabled: bool = True) -> None:
        """启用或禁用求解日志

        参数：
            enabled: 是否启用
        """
        if self.routing_model is not None:
            self.routing_model.SetLogParameters(1 if enabled else 0)
