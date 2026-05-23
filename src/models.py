"""数据模型定义模块"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class UrgencyLevel(Enum):
    """紧急程度枚举"""
    NORMAL = "normal"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class VehicleStatus(Enum):
    """车辆状态枚举"""
    AVAILABLE = "available"
    IN_USE = "in_use"
    MAINTENANCE = "maintenance"
    OFF_DUTY = "off_duty"


@dataclass
class Patient:
    """患者数据类"""
    id: str
    name: str
    pickup_location: str  # 地址
    destination_hospital: str  # 目标医院ID
    appointment_time: datetime  # 预约时间
    urgency_level: UrgencyLevel = UrgencyLevel.NORMAL
    special_requirements: Optional[str] = None  # 特殊需求（如轮椅担架）


@dataclass
class Vehicle:
    """车辆数据类"""
    id: str
    capacity: int  # 载重/空间
    current_location: str  # 当前位置
    status: VehicleStatus = VehicleStatus.AVAILABLE


@dataclass
class Driver:
    """司机数据类"""
    id: str
    name: str
    shift_start: datetime  # 班次开始时间
    shift_end: datetime  # 班次结束时间
    vehicle_id: Optional[str] = None  # 关联车辆
    max_driving_hours: float = 8.0  # 最大驾驶时长


@dataclass
class Hospital:
    """医院数据类"""
    id: str
    name: str
    location: str  # 地址
    parking_capacity: int  # 停车位总数
    parking_availability: Dict[str, int] = field(default_factory=dict)  # 时间段->可用位数


@dataclass
class TransferRequest:
    """转诊请求数据类"""
    patient: Patient
    pickup_address: str
    destination: str  # 目标医院ID
    time_window_start: datetime  # 时间窗开始
    time_window_end: datetime  # 时间窗结束
    priority: int = 0  # 优先级（数值越大优先级越高）
    is_assigned: bool = False  # 是否已分配


@dataclass
class RouteSolution:
    """路线解数据类"""
    route: List[str]  # 路线节点列表
    total_distance: float  # 总距离(km)
    total_time: float  # 总时间(分钟)
    driver_id: str
    vehicle_id: str
    requests: List[str] = field(default_factory=list)  # 服务的转诊请求ID列表


@dataclass
class SolverConfig:
    """求解器配置"""
    time_limit: int = 60  # 时间限制(秒)
    iterations: int = 1000  # 迭代次数
    parallel_search: bool = True  # 并行搜索
    metaheuristic: str = "GREEDY_DESCENT"  # 元启发式算法


@dataclass
class DistanceMatrix:
    """距离矩阵"""
    locations: List[str]  # 地点列表
    distances: List[List[float]]  # 距离矩阵
    times: List[List[float]]  # 时间矩阵


def validate_patient(patient: Patient) -> List[str]:
    """验证患者数据，返回错误列表"""
    errors = []
    if not patient.id:
        errors.append("患者ID不能为空")
    if not patient.name:
        errors.append("患者姓名不能为空")
    if not patient.pickup_location:
        errors.append("接诊地址不能为空")
    if not patient.destination_hospital:
        errors.append("目标医院不能为空")
    if patient.appointment_time is None:
        errors.append("预约时间不能为空")
    return errors


def validate_driver(driver: Driver) -> List[str]:
    """验证司机数据，返回错误列表"""
    errors = []
    if not driver.id:
        errors.append("司机ID不能为空")
    if not driver.name:
        errors.append("司机姓名不能为空")
    if driver.shift_start >= driver.shift_end:
        errors.append("班次开始时间须早于结束时间")
    if driver.max_driving_hours <= 0:
        errors.append("最大驾驶时长须大于0")
    return errors


def validate_vehicle(vehicle: Vehicle) -> List[str]:
    """验证车辆数据，返回错误列表"""
    errors = []
    if not vehicle.id:
        errors.append("车辆ID不能为空")
    if vehicle.capacity <= 0:
        errors.append("车辆容量须大于0")
    return errors


def validate_hospital(hospital: Hospital) -> List[str]:
    """验证医院数据，返回错误列表"""
    errors = []
    if not hospital.id:
        errors.append("医院ID不能为空")
    if not hospital.name:
        errors.append("医院名称不能为空")
    if hospital.parking_capacity < 0:
        errors.append("停车位容量不能为负")
    return errors


def validate_transfer_request(request: TransferRequest) -> List[str]:
    """验证转诊请求，返回错误列表"""
    errors = []
    if not request.pickup_address:
        errors.append("接诊地址不能为空")
    if not request.destination:
        errors.append("目标医院不能为空")
    if request.time_window_start > request.time_window_end:
        errors.append("时间窗开始时间须早于结束时间")
    return errors