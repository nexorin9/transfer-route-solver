#!/usr/bin/env python3
"""示例数据生成脚本

生成模拟真实场景的示例数据，用于测试和演示。
输出到 data/sample/ 目录。
"""

import csv
import json
import random
import os
from datetime import datetime, timedelta
from pathlib import Path


# 基础路径
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
SAMPLE_DIR = PROJECT_DIR / "data" / "sample"
DATA_DIR = PROJECT_DIR / "data"


def ensure_dirs():
    """确保输出目录存在"""
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"确保目录存在: {SAMPLE_DIR}")


# ===== 武汉市真实地名作为基础数据 =====
DISTRICTS = [
    ("江岸区", 30.5928, 114.3055),
    ("武昌区", 30.5610, 114.3125),
    ("汉阳区", 30.5490, 114.2650),
    ("硚口区", 30.5658, 114.2830),
    ("青山区", 30.6310, 114.3650),
    ("洪山区", 30.5420, 114.3550),
    ("东湖高新区", 30.4980, 114.4180),
    ("江汉区", 30.5790, 114.2890),
    ("沌口区", 30.4550, 114.2090),
    ("新洲区", 30.8620, 114.5090),
    ("蔡甸区", 30.4080, 114.1620),
    ("黄陂区", 30.7950, 114.3740),
    ("江夏区", 30.3480, 114.3130),
    ("东西湖区", 30.6120, 114.1350),
    ("汉南区", 30.3080, 114.1020),
]

STREETS = [
    "解放大道", "中山路", "龟北路", "沿河大道", "和平大道",
    "珞狮路", "光谷大道", "新华路", "东风大道", "邾城大街",
    "汉新路", "前川街", "纸坊大街", "金山大道", "纱帽街",
    "创业路", "体育路", "化学大道", "落雁路", "健康路",
]

HOSPITAL_NAMES = [
    "市第一人民医院",
    "市第二医院",
    "市第三人民医院",
    "市中心医院",
]

SURNAMES = ["张", "王", "李", "赵", "刘", "陈", "孙", "周", "吴", "郑", "黄", "杨", "林", "罗", "宋", "崔", "邓", "彭", "谢", "肖"]
NAMES = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋", "勇", "艳", "杰", "涛", "明", "超", "秀英", "桂英", "建华", "志强"]

SPECIAL_REQUIREMENTS = ["", "", "", "", "需要轮椅", "需要担架", "需要氧气袋", "无特殊需求"]
URGENCY_OPTIONS = ["normal", "urgent", "emergency"]


def generate_address(district_idx: int, street_idx: int, building_num: int) -> str:
    """生成地址"""
    district = DISTRICTS[district_idx % len(DISTRICTS)]
    street = STREETS[street_idx % len(STREETS)]
    return f"某市{district[0]}{street}{building_num}号"


def generate_patient_name() -> str:
    """生成患者姓名"""
    surname = random.choice(SURNAMES)
    name = random.choice(NAMES)
    return f"{surname}{name}"


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """计算两点间球面距离（公里）"""
    from math import radians, sin, cos, sqrt, atan2
    R = 6371.0  # 地球半径（公里）

    lat1_rad = radians(lat1)
    lat2_rad = radians(lat2)
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)

    a = sin(delta_lat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c


def generate_locations(num_locations: int) -> list:
    """生成50个地点的经纬度（含医院）"""
    locations = []
    used_combinations = set()

    # 生成患者住所位置
    for i in range(num_locations):
        while True:
            district = random.choice(DISTRICTS)
            lat = district[1] + random.uniform(-0.05, 0.05)
            lon = district[2] + random.uniform(-0.05, 0.05)
            key = (round(lat, 4), round(lon, 4))
            if key not in used_combinations:
                used_combinations.add(key)
                break

        street = random.choice(STREETS)
        addr_num = random.randint(1, 999)
        address = f"某市{district[0]}{street}{addr_num}号"

        locations.append({
            "address": address,
            "latitude": round(lat, 6),
            "longitude": round(lon, 6)
        })

    # 添加3家医院位置
    hospital_locations = [
        (30.5850, 114.2900, "H001"),
        (30.5450, 114.2700, "H002"),
        (30.4800, 114.3500, "H003"),
        (30.5200, 114.2000, "H004"),
    ]

    for i, (lat, lon, hosp_id) in enumerate(hospital_locations):
        district_name = DISTRICTS[i % len(DISTRICTS)][0]
        locations.append({
            "address": hosp_id,
            "latitude": lat,
            "longitude": lon
        })

    return locations


def generate_transfers(num_records: int, locations: list) -> list:
    """生成转诊记录"""
    transfers = []
    base_date = datetime(2024, 1, 15, 6, 0, 0)

    hospital_ids = ["H001", "H002", "H003", "H004"]

    # 筛选出非医院地址
    patient_locations = [loc for loc in locations if not loc["address"].startswith("H")]

    for i in range(num_records):
        patient_id = f"P{i+1:03d}"
        patient_name = generate_patient_name()

        # 随机选择接诊地址
        pickup_loc = random.choice(patient_locations)
        pickup_address = pickup_loc["address"]

        # 随机选择目标医院
        destination_hospital = random.choice(hospital_ids)

        # 生成预约时间（当天6:00-20:00）
        hour = random.randint(6, 19)
        minute = random.choice([0, 15, 30, 45])
        appointment_time = base_date.replace(hour=hour, minute=minute)

        # 紧急程度（正常:紧急:紧急 = 6:3:1）
        urgency = random.choices(
            URGENCY_OPTIONS,
            weights=[0.6, 0.3, 0.1],
            k=1
        )[0]
        special_req = random.choice(SPECIAL_REQUIREMENTS)

        transfers.append({
            "patient_id": patient_id,
            "patient_name": patient_name,
            "pickup_address": pickup_address,
            "destination_hospital": destination_hospital,
            "appointment_time": appointment_time.strftime("%Y-%m-%d %H:%M:%S"),
            "urgency": urgency,
            "special_requirements": special_req
        })

    return transfers


def generate_drivers(num_drivers: int) -> list:
    """生成司机班次"""
    drivers = []
    base_date = datetime(2024, 1, 15)

    driver_names = [
        "王师傅", "李师傅", "张师傅", "刘师傅", "陈师傅",
        "赵师傅", "孙师傅", "周师傅", "吴师傅", "郑师傅"
    ]

    # 早班：6:00-14:00, 6:30-14:30, 7:00-15:00
    # 中班：8:00-16:00, 8:30-16:30, 9:00-17:00
    # 晚班：10:00-18:00

    shift_times = [
        (6, 0, 14, 0),
        (6, 30, 14, 30),
        (7, 0, 15, 0),
        (7, 30, 15, 30),
        (8, 0, 16, 0),
        (8, 30, 16, 30),
        (9, 0, 17, 0),
        (10, 0, 18, 0),
        (9, 30, 17, 30),
        (6, 0, 14, 0),
    ]

    vehicle_ids = ["V001", "V002", "V003", "V004", "V005", "V006", "", "", "", ""]

    for i in range(num_drivers):
        driver_id = f"D{i+1:03d}"
        driver_name = driver_names[i % len(driver_names)]

        shift_start_h, shift_start_m, shift_end_h, shift_end_m = shift_times[i % len(shift_times)]
        shift_start = base_date.replace(hour=shift_start_h, minute=shift_start_m)
        shift_end = base_date.replace(hour=shift_end_h, minute=shift_end_m)

        drivers.append({
            "driver_id": driver_id,
            "driver_name": driver_name,
            "shift_start": shift_start.strftime("%Y-%m-%d %H:%M:%S"),
            "shift_end": shift_end.strftime("%Y-%m-%d %H:%M:%S"),
            "vehicle_id": vehicle_ids[i],
            "max_driving_hours": "8.0"
        })

    return drivers


def generate_vehicles(num_vehicles: int) -> list:
    """生成车辆信息"""
    vehicles = []
    capacities = [4, 4, 6, 4, 6, 6]
    locations = [
        "某市中心停车场",
        "某市东区停车场",
        "某市西区停车场",
        "某市南区停车场",
        "某市北区停车场",
        "某市高新区停车场",
    ]

    for i in range(num_vehicles):
        vehicle_id = f"V{i+1:03d}"
        vehicles.append({
            "vehicle_id": vehicle_id,
            "capacity": capacities[i % len(capacities)],
            "current_location": locations[i % len(locations)],
            "status": "available"
        })

    return vehicles


def generate_hospitals(num_hospitals: int) -> list:
    """生成医院信息（含停车位状态）"""
    hospitals = []
    parking_capacities = [50, 30, 40, 35]

    for i in range(num_hospitals):
        hospital_id = f"H00{i+1}"
        hospitals.append({
            "hospital_id": hospital_id,
            "hospital_name": HOSPITAL_NAMES[i % len(HOSPITAL_NAMES)],
            "location": f"某市{DISTRICTS[i % len(DISTRICTS)][0]}健康路{random.randint(100, 999)}号",
            "parking_capacity": parking_capacities[i % len(parking_capacities)]
        })

    return hospitals


def generate_parking_schedule(hospitals: list, transfers: list) -> dict:
    """生成医院停车位时段可用性表"""
    schedule = {}

    for hospital in hospitals:
        hosp_id = hospital["hospital_id"]
        capacity = hospital["parking_capacity"]

        # 生成一天内各时段的停车位可用数
        # 假设工作时间（6:00-20:00）内停车位逐渐被占用
        time_slots = {}
        base_date = datetime(2024, 1, 15)

        for hour in range(6, 20):
            # 按小时生成可用车位数，模拟真实占用情况
            # 早上刚开始多，午餐前后低谷
            if hour < 9:
                available = int(capacity * 0.8)
            elif hour < 11:
                available = int(capacity * 0.5)
            elif hour < 14:
                available = int(capacity * 0.3)  # 午餐前后最低
            elif hour < 17:
                available = int(capacity * 0.6)
            else:
                available = int(capacity * 0.7)

            time_key = f"2024-01-15 {hour:02d}:00"
            time_slots[time_key] = available

        schedule[hosp_id] = time_slots

    return schedule


def save_transfers_csv(transfers: list):
    """保存转诊记录CSV"""
    fieldnames = ["patient_id", "patient_name", "pickup_address", "destination_hospital",
                  "appointment_time", "urgency", "special_requirements"]

    output_path = SAMPLE_DIR / "sample_transfers.csv"
    with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(transfers)

    print(f"已生成: {output_path}")


def save_drivers_csv(drivers: list):
    """保存司机班次CSV"""
    fieldnames = ["driver_id", "driver_name", "shift_start", "shift_end", "vehicle_id", "max_driving_hours"]

    output_path = SAMPLE_DIR / "sample_drivers.csv"
    with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(drivers)

    print(f"已生成: {output_path}")


def save_vehicles_csv(vehicles: list):
    """保存车辆信息CSV"""
    fieldnames = ["vehicle_id", "capacity", "current_location", "status"]

    output_path = SAMPLE_DIR / "sample_vehicles.csv"
    with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(vehicles)

    print(f"已生成: {output_path}")


def save_hospitals_csv(hospitals: list):
    """保存医院信息CSV"""
    fieldnames = ["hospital_id", "hospital_name", "location", "parking_capacity"]

    output_path = SAMPLE_DIR / "sample_hospitals.csv"
    with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(hospitals)

    print(f"已生成: {output_path}")


def save_locations_json(locations: list):
    """保存位置坐标JSON"""
    output_path = SAMPLE_DIR / "sample_locations.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(locations, f, ensure_ascii=False, indent=2)

    print(f"已生成: {output_path}")


def save_parking_schedule_json(parking_schedule: dict):
    """保存停车位时段表JSON"""
    output_path = SAMPLE_DIR / "sample_parking_schedule.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(parking_schedule, f, ensure_ascii=False, indent=2)

    print(f"已生成: {output_path}")


def save_transfers_json(transfers: list):
    """保存转诊记录JSON（额外格式）"""
    output_path = SAMPLE_DIR / "sample_transfers.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(transfers, f, ensure_ascii=False, indent=2)

    print(f"已生成: {output_path}")


def validate_data_consistency(transfers: list, locations: list, hospitals: list):
    """验证数据一致性"""
    print("\n=== 数据一致性验证 ===")

    # 验证转诊记录中的地址都在locations中
    location_addresses = set(loc["address"] for loc in locations)
    hospital_ids = set(hosp["hospital_id"] for hosp in hospitals)

    errors = []

    for transfer in transfers:
        pickup = transfer["pickup_address"]
        dest = transfer["destination_hospital"]

        if pickup not in location_addresses:
            errors.append(f"转诊记录 {transfer['patient_id']}: 地址 '{pickup}' 不在位置列表中")

        if dest not in hospital_ids:
            errors.append(f"转诊记录 {transfer['patient_id']}: 目标医院 '{dest}' 不在医院列表中")

    if errors:
        print("发现数据不一致问题:")
        for err in errors:
            print(f"  - {err}")
    else:
        print("数据一致性验证通过")

    # 统计信息
    print(f"\n生成数据统计:")
    print(f"  - 转诊记录: {len(transfers)} 条")
    hospital_count = len([l for l in locations if l["address"].startswith("H")])
    print(f"  - 位置点数: {len(locations)} 个（含{hospital_count}家医院）")
    print(f"  - 医院数量: {len(hospitals)} 家")
    print(f"  - 紧急程度分布: normal={sum(1 for t in transfers if t['urgency']=='normal')}, "
          f"urgent={sum(1 for t in transfers if t['urgency']=='urgent')}, "
          f"emergency={sum(1 for t in transfers if t['urgency']=='emergency')}")


def main():
    """主函数"""
    print("=" * 60)
    print("TransferRoute Solver - 示例数据生成脚本")
    print("=" * 60)

    # 确保目录存在
    ensure_dirs()

    # 设置随机种子（可选，用于复现）
    random.seed(42)

    # 生成数据
    print("\n正在生成数据...")

    # 1. 先生成50个位置点
    locations = generate_locations(50)
    print(f"生成位置点: {len(locations)} 个")

    # 2. 生成4家医院
    hospitals = generate_hospitals(4)
    print(f"生成医院: {len(hospitals)} 家")

    # 3. 生成50条转诊记录
    transfers = generate_transfers(50, locations)
    print(f"生成转诊记录: {len(transfers)} 条")

    # 4. 生成10名司机
    drivers = generate_drivers(10)
    print(f"生成司机班次: {len(drivers)} 条")

    # 5. 生成6辆车
    vehicles = generate_vehicles(6)
    print(f"生成车辆: {len(vehicles)} 辆")

    # 6. 生成停车位时段表
    parking_schedule = generate_parking_schedule(hospitals, transfers)
    print(f"生成停车位时段表: {len(parking_schedule)} 家医院")

    # 保存数据
    print("\n正在保存数据...")
    save_transfers_csv(transfers)
    save_drivers_csv(drivers)
    save_vehicles_csv(vehicles)
    save_hospitals_csv(hospitals)
    save_locations_json(locations)
    save_parking_schedule_json(parking_schedule)
    save_transfers_json(transfers)

    # 验证数据一致性
    validate_data_consistency(transfers, locations, hospitals)

    print("\n" + "=" * 60)
    print("示例数据生成完成！")
    print(f"输出目录: {SAMPLE_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()