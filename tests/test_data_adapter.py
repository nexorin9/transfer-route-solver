"""数据适配层单元测试"""

import pytest
import csv
import json
from pathlib import Path
from datetime import datetime

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from data_adapter import (
    parse_datetime,
    validate_transfer_data,
    read_transfer_requests_csv,
    read_transfer_requests_json,
    read_drivers_csv,
    read_vehicles_csv,
    read_hospitals_csv,
    build_driver_schedule,
    validate_driver_data,
    validate_vehicle_data,
    validate_hospital_data,
    get_transfer_summary,
    get_parking_availability,
    check_parking_constraint
)
from models import UrgencyLevel, Hospital, TransferRequest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))
from distance_matrix import (
    haversine_distance,
    build_distance_matrix,
    build_time_matrix,
    DistanceMatrixGenerator,
    load_location_cache
)


class TestParseDatetime:
    """测试日期时间解析"""

    def test_standard_format(self):
        dt = parse_datetime("2024-01-15 08:30:00")
        assert dt == datetime(2024, 1, 15, 8, 30, 0)

    def test_date_only(self):
        dt = parse_datetime("2024-01-15")
        assert dt == datetime(2024, 1, 15, 0, 0, 0)

    def test_slash_separator(self):
        dt = parse_datetime("2024/01/15 08:30:00")
        assert dt == datetime(2024, 1, 15, 8, 30, 0)

    def test_time_only(self):
        dt = parse_datetime("08:30:00 2024-01-15")
        assert dt == datetime(2024, 1, 15, 8, 30, 0)

    def test_invalid_format(self):
        with pytest.raises(ValueError):
            parse_datetime("invalid-date-format")


class TestValidateTransferData:
    """测试转诊数据验证"""

    def test_valid_data(self):
        data = {
            "patient_id": "P001",
            "patient_name": "张三",
            "pickup_address": "某市某区某街道123号",
            "destination_hospital": "H001",
            "appointment_time": "2024-01-15 08:30:00",
            "urgency": "normal"
        }
        errors = validate_transfer_data(data)
        assert len(errors) == 0

    def test_missing_patient_id(self):
        data = {
            "patient_name": "张三",
            "pickup_address": "某市某区某街道123号",
            "destination_hospital": "H001",
            "appointment_time": "2024-01-15 08:30:00",
            "urgency": "normal"
        }
        errors = validate_transfer_data(data)
        assert "patient_id 不能为空" in errors

    def test_invalid_urgency(self):
        data = {
            "patient_id": "P001",
            "patient_name": "张三",
            "pickup_address": "某市某区某街道123号",
            "destination_hospital": "H001",
            "appointment_time": "2024-01-15 08:30:00",
            "urgency": "invalid"
        }
        errors = validate_transfer_data(data)
        assert any("urgency 须为" in e for e in errors)


class TestReadTransferRequestsCSV:
    """测试CSV读取"""

    def test_read_sample_csv(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_transfers.csv'
        if not csv_path.exists():
            pytest.skip("Sample CSV not found")

        requests = read_transfer_requests_csv(str(csv_path))
        assert len(requests) == 20

        # 验证第一条记录
        first = requests[0]
        assert first.patient.id == "P001"
        assert first.patient.name == "张三"
        assert first.patient.urgency_level == UrgencyLevel.NORMAL

    def test_read_csv_with_urgent(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_transfers.csv'
        if not csv_path.exists():
            pytest.skip("Sample CSV not found")

        requests = read_transfer_requests_csv(str(csv_path))
        urgent_count = sum(1 for r in requests if r.patient.urgency_level == UrgencyLevel.URGENT)
        assert urgent_count >= 1

    def test_read_csv_with_emergency(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_transfers.csv'
        if not csv_path.exists():
            pytest.skip("Sample CSV not found")

        requests = read_transfer_requests_csv(str(csv_path))
        emergency_count = sum(1 for r in requests if r.patient.urgency_level == UrgencyLevel.EMERGENCY)
        assert emergency_count >= 1

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            read_transfer_requests_csv("nonexistent_file.csv")


class TestValidateDriverData:
    """测试司机数据验证"""

    def test_valid_driver_data(self):
        data = {
            "driver_id": "D001",
            "driver_name": "王师傅",
            "shift_start": "2024-01-15 06:00:00",
            "shift_end": "2024-01-15 14:00:00",
            "max_driving_hours": "8.0"
        }
        errors = validate_driver_data(data)
        assert len(errors) == 0

    def test_missing_driver_id(self):
        data = {
            "driver_name": "王师傅",
            "shift_start": "2024-01-15 06:00:00",
            "shift_end": "2024-01-15 14:00:00"
        }
        errors = validate_driver_data(data)
        assert any("driver_id" in e for e in errors)

    def test_invalid_time_order(self):
        data = {
            "driver_id": "D001",
            "driver_name": "王师傅",
            "shift_start": "2024-01-15 14:00:00",
            "shift_end": "2024-01-15 06:00:00"
        }
        errors = validate_driver_data(data)
        assert any("shift_start 须早于 shift_end" in e for e in errors)


class TestValidateVehicleData:
    """测试车辆数据验证"""

    def test_valid_vehicle_data(self):
        data = {
            "vehicle_id": "V001",
            "capacity": "4",
            "current_location": "某市中心停车场",
            "status": "available"
        }
        errors = validate_vehicle_data(data)
        assert len(errors) == 0

    def test_invalid_capacity(self):
        data = {
            "vehicle_id": "V001",
            "capacity": "-1",
            "current_location": "某市中心停车场",
            "status": "available"
        }
        errors = validate_vehicle_data(data)
        assert any("capacity 须大于 0" in e for e in errors)

    def test_invalid_status(self):
        data = {
            "vehicle_id": "V001",
            "capacity": "4",
            "current_location": "某市中心停车场",
            "status": "invalid_status"
        }
        errors = validate_vehicle_data(data)
        assert any("status 须为" in e for e in errors)


class TestValidateHospitalData:
    """测试医院数据验证"""

    def test_valid_hospital_data(self):
        data = {
            "hospital_id": "H001",
            "hospital_name": "市第一人民医院",
            "location": "市中心路123号",
            "parking_capacity": "50"
        }
        errors = validate_hospital_data(data)
        assert len(errors) == 0

    def test_missing_hospital_id(self):
        data = {
            "hospital_name": "市第一人民医院",
            "location": "市中心路123号",
            "parking_capacity": "50"
        }
        errors = validate_hospital_data(data)
        assert any("hospital_id" in e for e in errors)

    def test_negative_parking_capacity(self):
        data = {
            "hospital_id": "H001",
            "hospital_name": "市第一人民医院",
            "location": "市中心路123号",
            "parking_capacity": "-5"
        }
        errors = validate_hospital_data(data)
        assert any("parking_capacity 不能为负" in e for e in errors)


class TestReadHospitalsCSV:
    """测试医院CSV读取"""

    def test_read_sample_hospitals(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_hospitals.csv'
        if not csv_path.exists():
            pytest.skip("Sample hospitals CSV not found")

        hospitals = read_hospitals_csv(str(csv_path))
        assert len(hospitals) == 3

        first = hospitals[0]
        assert first.id == "H001"
        assert first.name == "市第一人民医院"
        assert first.parking_capacity == 50

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            read_hospitals_csv("nonexistent_hospitals.csv")


class TestParkingAvailability:
    """测试停车位可用性查询"""

    def test_get_parking_availability(self):
        from models import Hospital
        hospital = Hospital(
            id="H001",
            name="市第一人民医院",
            location="市中心路123号",
            parking_capacity=50,
            parking_availability={}
        )
        avail = get_parking_availability(hospital, None)
        assert avail == 50

    def test_check_parking_constraint_enough(self):
        from models import Hospital
        hospital = Hospital(
            id="H001",
            name="市第一人民医院",
            location="市中心路123号",
            parking_capacity=50,
            parking_availability={}
        )
        ok = check_parking_constraint(hospital, None, required_slots=1)
        assert ok is True

    def test_check_parking_constraint_not_enough(self):
        from models import Hospital
        hospital = Hospital(
            id="H001",
            name="市第一人民医院",
            location="市中心路123号",
            parking_capacity=0,
            parking_availability={}
        )
        ok = check_parking_constraint(hospital, None, required_slots=1)
        assert ok is False


class TestReadDriversCSV:
    """测试司机CSV读取"""

    def test_read_sample_drivers(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_drivers.csv'
        if not csv_path.exists():
            pytest.skip("Sample drivers CSV not found")

        drivers = read_drivers_csv(str(csv_path))
        assert len(drivers) == 8

        first = drivers[0]
        assert first.id == "D001"
        assert first.name == "王师傅"
        assert first.vehicle_id == "V001"

    def test_drivers_with_no_vehicle(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_drivers.csv'
        if not csv_path.exists():
            pytest.skip("Sample drivers CSV not found")

        drivers = read_drivers_csv(str(csv_path))
        # D006, D007, D008 没有关联车辆
        no_vehicle = [d for d in drivers if d.vehicle_id is None]
        assert len(no_vehicle) >= 3


class TestReadVehiclesCSV:
    """测试车辆CSV读取"""

    def test_read_sample_vehicles(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_vehicles.csv'
        if not csv_path.exists():
            pytest.skip("Sample vehicles CSV not found")

        vehicles = read_vehicles_csv(str(csv_path))
        assert len(vehicles) == 5

        first = vehicles[0]
        assert first.id == "V001"
        assert first.capacity == 4
        assert first.status.value == "available"


class TestBuildDriverSchedule:
    """测试司机班次表构建"""

    def test_build_schedule(self):
        from models import Driver
        from datetime import datetime

        drivers = [
            Driver(
                id="D001",
                name="王师傅",
                shift_start=datetime(2024, 1, 15, 6, 0),
                shift_end=datetime(2024, 1, 15, 14, 0),
                vehicle_id="V001",
                max_driving_hours=8.0
            )
        ]

        schedule = build_driver_schedule(drivers)
        assert "D001" in schedule
        assert schedule["D001"]["available"] is True
        assert schedule["D001"]["working_hours"] == 8.0


class TestGetTransferSummary:
    """测试汇总统计"""

    def test_summary(self):
        csv_path = Path(__file__).parent.parent / 'data' / 'sample_transfers.csv'
        if not csv_path.exists():
            pytest.skip("Sample CSV not found")

        requests = read_transfer_requests_csv(str(csv_path))
        summary = get_transfer_summary(requests)

        assert summary["total_requests"] == 20
        assert summary["normal"] >= 10
        assert summary["urgent"] >= 1
        assert summary["emergency"] >= 1
        assert summary["target_hospitals"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


class TestHaversineDistance:
    """测试 Haversine 距离计算"""

    def test_same_point(self):
        d = haversine_distance(30.5928, 114.3055, 30.5928, 114.3055)
        assert d == 0.0

    def test_known_distance(self):
        # 武汉两个地点之间的距离（约8km）
        d = haversine_distance(30.6120, 114.3070, 30.5450, 114.2700)
        assert 5 < d < 15

    def test_symmetry(self):
        d1 = haversine_distance(30.5928, 114.3055, 30.5610, 114.3125)
        d2 = haversine_distance(30.5610, 114.3125, 30.5928, 114.3055)
        assert abs(d1 - d2) < 0.001


class TestBuildDistanceMatrix:
    """测试距离矩阵构建"""

    def test_build_matrix(self):
        locations = [
            ("L001", 30.5928, 114.3055),
            ("L002", 30.5610, 114.3125),
            ("L003", 30.5490, 114.2650)
        ]
        matrix = build_distance_matrix(locations)
        assert len(matrix) == 3
        assert len(matrix[0]) == 3
        assert matrix[0][0] == 0.0
        assert matrix[0][1] > 0

    def test_matrix_symmetry(self):
        locations = [
            ("L001", 30.5928, 114.3055),
            ("L002", 30.5610, 114.3125)
        ]
        matrix = build_distance_matrix(locations)
        assert abs(matrix[0][1] - matrix[1][0]) < 0.001


class TestBuildTimeMatrix:
    """测试时间矩阵构建"""

    def test_time_matrix(self):
        distances = [[0.0, 10.0], [10.0, 0.0]]
        times = build_time_matrix(distances, avg_speed=40.0)
        assert times[0][1] == 15.0  # 10km / 40km/h * 60 = 15min
        assert times[1][0] == 15.0


class TestDistanceMatrixGenerator:
    """测试距离矩阵生成器"""

    def test_add_location(self):
        gen = DistanceMatrixGenerator()
        gen.add_location("L001", 30.5928, 114.3055)
        gen.add_location("L002", 30.5610, 114.3125)
        assert len(gen.locations) == 2
        assert gen.location_index["L001"] == 0
        assert gen.location_index["L002"] == 1

    def test_build_and_get_distance(self):
        gen = DistanceMatrixGenerator()
        gen.add_location("L001", 30.5928, 114.3055)
        gen.add_location("L002", 30.5610, 114.3125)
        gen.build()
        d = gen.get_distance("L001", "L002")
        assert d > 0

    def test_get_time(self):
        gen = DistanceMatrixGenerator(avg_speed=40.0)
        gen.add_location("L001", 30.5928, 114.3055)
        gen.add_location("L002", 30.5610, 114.3125)
        gen.build()
        t = gen.get_time("L001", "L002")
        assert t > 0

    def test_to_distance_matrix_model(self):
        gen = DistanceMatrixGenerator()
        gen.add_location("L001", 30.5928, 114.3055)
        gen.add_location("L002", 30.5610, 114.3125)
        gen.build()
        dm = gen.to_distance_matrix_model()
        assert len(dm.locations) == 2
        assert len(dm.distances) == 2
        assert len(dm.times) == 2


class TestLoadLocationCache:
    """测试地点缓存加载"""

    def test_load_sample_locations(self):
        json_path = Path(__file__).parent.parent / 'data' / 'sample_locations.json'
        if not json_path.exists():
            pytest.skip("Sample locations JSON not found")

        cache = load_location_cache(str(json_path))
        assert len(cache) >= 20
        # 验证有医院ID的条目
        assert "H001" in cache
        assert "H002" in cache
        assert "H003" in cache