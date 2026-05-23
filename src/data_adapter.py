"""数据适配层 - 转诊记录读取"""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

try:
    from .models import (
        Patient, TransferRequest, UrgencyLevel, Vehicle, Driver, Hospital,
        validate_patient, validate_transfer_request, validate_driver,
        validate_vehicle, validate_hospital, VehicleStatus
    )
except ImportError:
    from models import (
        Patient, TransferRequest, UrgencyLevel, Vehicle, Driver, Hospital,
        validate_patient, validate_transfer_request, validate_driver,
        validate_vehicle, validate_hospital, VehicleStatus
    )


def parse_datetime(date_string: str) -> datetime:
    """解析多种日期时间格式

    支持格式：
    - YYYY-MM-DD HH:MM:SS
    - YYYY-MM-DD HH:MM
    - YYYY/MM/DD HH:MM:SS
    - YYYY/MM/DD HH:MM
    - YYYY-MM-DD
    - YYYY/MM/DD
    - HH:MM:SS YYYY-MM-DD (可选)
    """
    date_string = date_string.strip()

    # 常见格式尝试
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
        "%H:%M:%S %Y-%m-%d",
        "%H:%M %Y-%m-%d",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    # 尝试自动识别（适用于混合格式）
    separators = ['-', '/']
    for sep in separators:
        parts = date_string.split(' ')
        if len(parts) >= 1:
            date_parts = parts[0].split(sep)
            if len(date_parts) == 3:
                # 判断是 YMD 还是 DMY
                if int(date_parts[0]) > 31:
                    # 应该是 YMD
                    try:
                        return datetime.strptime(date_string, f"%Y{sep}%m{sep}%d %H:%M:%S")
                    except:
                        try:
                            return datetime.strptime(date_string, f"%Y{sep}%m{sep}%d")
                        except:
                            continue
                elif int(date_parts[2]) > 31:
                    # 应该是 DMY (但年份在最后)
                    try:
                        day = int(date_parts[0])
                        month = int(date_parts[1])
                        year = int(date_parts[2])
                        if len(parts) > 1:
                            time_parts = parts[1].split(':')
                            hour = int(time_parts[0])
                            minute = int(time_parts[1]) if len(time_parts) > 1 else 0
                            second = int(time_parts[2]) if len(time_parts) > 2 else 0
                            return datetime(year, month, day, hour, minute, second)
                        else:
                            return datetime(year, month, day)
                    except:
                        continue

    raise ValueError(f"无法解析日期时间格式: {date_string}")


def validate_transfer_data(data: Dict[str, Any]) -> List[str]:
    """验证转诊数据必填字段和格式

    必填字段：
    - patient_id: 患者ID
    - patient_name: 患者姓名
    - pickup_address: 接诊地址
    - destination_hospital: 目标医院
    - appointment_time: 预约时间
    - urgency: 紧急程度（normal/urgent/emergency）
    """
    errors = []

    if not data.get('patient_id'):
        errors.append("patient_id 不能为空")
    if not data.get('patient_name'):
        errors.append("patient_name 不能为空")
    if not data.get('pickup_address'):
        errors.append("pickup_address 不能为空")
    if not data.get('destination_hospital'):
        errors.append("destination_hospital 不能为空")

    # 验证预约时间格式
    appointment_time = data.get('appointment_time')
    if appointment_time:
        try:
            parse_datetime(str(appointment_time))
        except ValueError as e:
            errors.append(f"appointment_time 格式错误: {e}")
    else:
        errors.append("appointment_time 不能为空")

    # 验证紧急程度
    urgency = data.get('urgency', '').lower()
    valid_urgency = ['normal', 'urgent', 'emergency']
    if urgency not in valid_urgency:
        errors.append(f"urgency 须为 {valid_urgency} 之一")

    return errors


def read_transfer_requests_csv(file_path: str) -> List[TransferRequest]:
    """读取转诊申请CSV文件

    CSV格式：
    patient_id,patient_name,pickup_address,destination_hospital,appointment_time,urgency,special_requirements

    参数：
        file_path: CSV文件路径

    返回：
        TransferRequest 列表
    """
    requests = []
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"转诊记录文件不存在: {file_path}")

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # 验证数据
                errors = validate_transfer_data(row)
                if errors:
                    raise ValueError(f"数据验证失败: {', '.join(errors)}")

                # 解析紧急程度
                urgency_str = row.get('urgency', 'normal').lower()
                urgency = UrgencyLevel.NORMAL
                if urgency_str == 'urgent':
                    urgency = UrgencyLevel.URGENT
                elif urgency_str == 'emergency':
                    urgency = UrgencyLevel.EMERGENCY

                # 解析时间窗（预约时间前后1小时）
                appointment_time = parse_datetime(row['appointment_time'])
                time_window_start = appointment_time
                time_window_end = appointment_time

                # 创建患者对象
                patient = Patient(
                    id=row['patient_id'],
                    name=row['patient_name'],
                    pickup_location=row['pickup_address'],
                    destination_hospital=row['destination_hospital'],
                    appointment_time=appointment_time,
                    urgency_level=urgency,
                    special_requirements=row.get('special_requirements', '')
                )

                # 创建转诊请求
                request = TransferRequest(
                    patient=patient,
                    pickup_address=row['pickup_address'],
                    destination=row['destination_hospital'],
                    time_window_start=time_window_start,
                    time_window_end=time_window_end,
                    priority=_urgency_to_priority(urgency)
                )
                requests.append(request)

            except Exception as e:
                raise ValueError(f"解析转诊记录失败 (row {reader.line_num}): {e}")

    return requests


def _urgency_to_priority(urgency: UrgencyLevel) -> int:
    """将紧急程度转换为优先级数值"""
    mapping = {
        UrgencyLevel.NORMAL: 0,
        UrgencyLevel.URGENT: 5,
        UrgencyLevel.EMERGENCY: 10
    }
    return mapping.get(urgency, 0)


def read_transfer_requests_json(file_path: str) -> List[TransferRequest]:
    """从JSON文件读取转诊请求

    JSON格式：
    [
        {
            "patient_id": "P001",
            "patient_name": "张三",
            "pickup_address": "某市某区某街道123号",
            "destination_hospital": "H001",
            "appointment_time": "2024-01-15 09:30:00",
            "urgency": "normal",
            "special_requirements": "需要轮椅"
        },
        ...
    ]
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"转诊记录文件不存在: {file_path}")

    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    requests = []
    for idx, item in enumerate(data):
        try:
            errors = validate_transfer_data(item)
            if errors:
                raise ValueError(f"数据验证失败: {', '.join(errors)}")

            urgency_str = item.get('urgency', 'normal').lower()
            urgency = UrgencyLevel.NORMAL
            if urgency_str == 'urgent':
                urgency = UrgencyLevel.URGENT
            elif urgency_str == 'emergency':
                urgency = UrgencyLevel.EMERGENCY

            appointment_time = parse_datetime(item['appointment_time'])

            patient = Patient(
                id=item['patient_id'],
                name=item['patient_name'],
                pickup_location=item['pickup_address'],
                destination_hospital=item['destination_hospital'],
                appointment_time=appointment_time,
                urgency_level=urgency,
                special_requirements=item.get('special_requirements', '')
            )

            request = TransferRequest(
                patient=patient,
                pickup_address=item['pickup_address'],
                destination=item['destination_hospital'],
                time_window_start=appointment_time,
                time_window_end=appointment_time,
                priority=_urgency_to_priority(urgency)
            )
            requests.append(request)

        except Exception as e:
            raise ValueError(f"解析转诊记录失败 (item {idx}): {e}")

    return requests


def read_drivers_csv(file_path: str) -> List[Driver]:
    """读取司机班次CSV文件

    CSV格式：
    driver_id,driver_name,shift_start,shift_end,vehicle_id,max_driving_hours

    参数：
        file_path: CSV文件路径

    返回：
        Driver 列表
    """
    drivers = []
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"司机班次文件不存在: {file_path}")

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                errors = validate_driver_data(row)
                if errors:
                    raise ValueError(f"数据验证失败: {', '.join(errors)}")

                driver = Driver(
                    id=row['driver_id'],
                    name=row['driver_name'],
                    shift_start=parse_datetime(row['shift_start']),
                    shift_end=parse_datetime(row['shift_end']),
                    vehicle_id=row.get('vehicle_id', '').strip() or None,
                    max_driving_hours=float(row.get('max_driving_hours', 8.0))
                )
                drivers.append(driver)

            except Exception as e:
                raise ValueError(f"解析司机记录失败 (row {reader.line_num}): {e}")

    return drivers


def validate_driver_data(data: Dict[str, Any]) -> List[str]:
    """验证司机数据必填字段和格式"""
    errors = []

    if not data.get('driver_id'):
        errors.append("driver_id 不能为空")
    if not data.get('driver_name'):
        errors.append("driver_name 不能为空")

    shift_start = data.get('shift_start')
    shift_end = data.get('shift_end')
    if shift_start and shift_end:
        try:
            start = parse_datetime(str(shift_start))
            end = parse_datetime(str(shift_end))
            if start >= end:
                errors.append("shift_start 须早于 shift_end")
        except ValueError as e:
            errors.append(f"时间格式错误: {e}")

    max_hours = data.get('max_driving_hours', '8.0')
    try:
        hours = float(max_hours)
        if hours <= 0:
            errors.append("max_driving_hours 须大于 0")
    except ValueError:
        errors.append("max_driving_hours 须为数字")

    return errors


def read_vehicles_csv(file_path: str) -> List[Vehicle]:
    """读取车辆信息CSV文件

    CSV格式：
    vehicle_id,capacity,current_location,status

    参数：
        file_path: CSV文件路径

    返回：
        Vehicle 列表
    """
    vehicles = []
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"车辆信息文件不存在: {file_path}")

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                errors = validate_vehicle_data(row)
                if errors:
                    raise ValueError(f"数据验证失败: {', '.join(errors)}")

                status_str = row.get('status', 'available').lower()
                status = VehicleStatus.AVAILABLE
                if status_str == 'in_use':
                    status = VehicleStatus.IN_USE
                elif status_str == 'maintenance':
                    status = VehicleStatus.MAINTENANCE
                elif status_str == 'off_duty':
                    status = VehicleStatus.OFF_DUTY

                vehicle = Vehicle(
                    id=row['vehicle_id'],
                    capacity=int(row['capacity']),
                    current_location=row['current_location'],
                    status=status
                )
                vehicles.append(vehicle)

            except Exception as e:
                raise ValueError(f"解析车辆记录失败 (row {reader.line_num}): {e}")

    return vehicles


def validate_vehicle_data(data: Dict[str, Any]) -> List[str]:
    """验证车辆数据必填字段和格式"""
    errors = []

    if not data.get('vehicle_id'):
        errors.append("vehicle_id 不能为空")

    capacity = data.get('capacity')
    if capacity:
        try:
            cap = int(capacity)
            if cap <= 0:
                errors.append("capacity 须大于 0")
        except ValueError:
            errors.append("capacity 须为整数")

    status = data.get('status', 'available').lower()
    valid_status = ['available', 'in_use', 'maintenance', 'off_duty']
    if status not in valid_status:
        errors.append(f"status 须为 {valid_status} 之一")

    return errors


def build_driver_schedule(drivers: List[Driver]) -> Dict[str, Any]:
    """根据班次时间构建调度可用性表

    参数：
        drivers: 司机列表

    返回：
        调度可用性字典 {driver_id: {available: bool, hours: float, ...}}
    """
    schedule = {}
    for driver in drivers:
        working_hours = (driver.shift_end - driver.shift_start).total_seconds() / 3600
        schedule[driver.id] = {
            'driver_id': driver.id,
            'driver_name': driver.name,
            'available': True,
            'shift_start': driver.shift_start,
            'shift_end': driver.shift_end,
            'max_hours': driver.max_driving_hours,
            'working_hours': working_hours,
            'vehicle_id': driver.vehicle_id
        }
    return schedule


def get_transfer_summary(requests: List[TransferRequest]) -> Dict[str, Any]:
    """获取转诊记录汇总统计"""
    total = len(requests)
    normal_count = sum(1 for r in requests if r.patient.urgency_level == UrgencyLevel.NORMAL)
    urgent_count = sum(1 for r in requests if r.patient.urgency_level == UrgencyLevel.URGENT)
    emergency_count = sum(1 for r in requests if r.patient.urgency_level == UrgencyLevel.EMERGENCY)

    hospitals = set(r.destination for r in requests)

    return {
        "total_requests": total,
        "normal": normal_count,
        "urgent": urgent_count,
        "emergency": emergency_count,
        "target_hospitals": len(hospitals),
        "hospitals": list(hospitals)
    }


def read_hospitals_csv(file_path: str) -> List[Hospital]:
    """读取医院信息CSV文件

    CSV格式：
    hospital_id,hospital_name,location,parking_capacity

    参数：
        file_path: CSV文件路径

    返回：
        Hospital 列表
    """
    hospitals = []
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"医院信息文件不存在: {file_path}")

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                errors = validate_hospital_data(row)
                if errors:
                    raise ValueError(f"数据验证失败: {', '.join(errors)}")

                hospital = Hospital(
                    id=row['hospital_id'],
                    name=row['hospital_name'],
                    location=row['location'],
                    parking_capacity=int(row['parking_capacity']),
                    parking_availability={}
                )
                hospitals.append(hospital)

            except Exception as e:
                raise ValueError(f"解析医院记录失败 (row {reader.line_num}): {e}")

    return hospitals


def validate_hospital_data(data: Dict[str, Any]) -> List[str]:
    """验证医院数据必填字段和格式"""
    errors = []

    if not data.get('hospital_id'):
        errors.append("hospital_id 不能为空")
    if not data.get('hospital_name'):
        errors.append("hospital_name 不能为空")

    capacity = data.get('parking_capacity')
    if capacity:
        try:
            cap = int(capacity)
            if cap < 0:
                errors.append("parking_capacity 不能为负")
        except ValueError:
            errors.append("parking_capacity 须为整数")

    return errors


def get_parking_availability(hospital: Hospital, check_time: datetime) -> int:
    """根据时间查询停车位可用性

    参数：
        hospital: 医院对象
        check_time: 查询时间

    返回：
        可用停车位数量
    """
    # 简单逻辑：如果有预设的 availability 字典，按时间段查询
    if hospital.parking_availability:
        time_key = check_time.strftime("%Y-%m-%d %H:00")
        return hospital.parking_availability.get(time_key, hospital.parking_capacity)

    # 默认：返回总容量（假设都可用）
    return hospital.parking_capacity


def check_parking_constraint(hospital: Hospital, check_time: datetime, required_slots: int = 1) -> bool:
    """检查目标医院在指定时间是否有停车位

    参数：
        hospital: 医院对象
        check_time: 计划到达时间
        required_slots: 需要的车位数

    返回：
        True 表示有足够停车位，False 表示不足
    """
    available = get_parking_availability(hospital, check_time)
    return available >= required_slots


def load_hospital_parking_schedule(file_path: str, requests: List[TransferRequest]) -> Dict[str, Dict[str, Any]]:
    """从JSON文件加载医院停车位时段信息，构建可用性表

    JSON格式：
    {
        "H001": {
            "2024-01-15 08:00": 3,
            "2024-01-15 09:00": 2,
            ...
        },
        ...
    }

    参数：
        file_path: JSON配置文件路径
        requests: 转诊请求列表（用于获取目标医院ID）

    返回：
        {hospital_id: {time_slot: available_slots}}
    """
    path = Path(file_path)
    if not path.exists():
        return {}

    with open(path, 'r', encoding='utf-8') as f:
        schedule = json.load(f)

    return schedule