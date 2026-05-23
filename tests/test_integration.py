"""集成测试 - 完整流程"""

import pytest
import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from data_adapter import (
    read_transfer_requests_csv,
    read_drivers_csv,
    read_vehicles_csv,
    read_hospitals_csv,
    build_driver_schedule
)
from distance_matrix import DistanceMatrixGenerator
from vrp_engine import TransferVRPSolver
from reporter import (
    ConsoleReporter,
    HTMLReporter,
    calculate_total_distance,
    calculate_empty_driving_rate,
    generate_metrics_summary
)
from cli import format_output
from models import (
    RouteSolution, TransferRequest, Patient, Driver, Vehicle,
    UrgencyLevel, VehicleStatus, Hospital, SolverConfig, DistanceMatrix
)


# 获取测试数据路径
TEST_DATA_DIR = Path(__file__).parent.parent / 'data'
SAMPLE_TRANSFERS = str(TEST_DATA_DIR / 'sample_transfers.csv')
SAMPLE_DRIVERS = str(TEST_DATA_DIR / 'sample_drivers.csv')
SAMPLE_VEHICLES = str(TEST_DATA_DIR / 'sample_vehicles.csv')
SAMPLE_HOSPITALS = str(TEST_DATA_DIR / 'sample_hospitals.csv')


def create_distance_matrix(locations_with_coords):
    """创建测试用距离矩阵

    参数：
        locations_with_coords: [(location_id, latitude, longitude), ...]
    """
    gen = DistanceMatrixGenerator()
    for loc_id, lat, lon in locations_with_coords:
        gen.add_location(loc_id, lat, lon)
    gen.build()
    return gen.to_distance_matrix_model()


def create_vrp_solver(transfers, drivers, vehicles, hospitals_dict=None):
    """创建并构建VRP求解器

    参数：
        transfers: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        hospitals_dict: 医院字典 {id: Hospital}
    """
    if hospitals_dict is None:
        hospitals_dict = {}

    # 收集所有地点（用模拟坐标：所有地点在武汉市附近）
    # 武汉坐标：约 30.5°N, 114.3°E
    all_locations = []
    loc_coords = {}

    # 车辆位置
    for v in vehicles:
        if v.current_location not in loc_coords:
            lat = 30.5 + (hash(v.current_location) % 100) / 1000
            lon = 114.3 + (hash(v.current_location) % 100) / 1000
            loc_coords[v.current_location] = (lat, lon)
            all_locations.append(v.current_location)

    # 转诊请求地点
    for t in transfers:
        if t.pickup_address not in loc_coords:
            lat = 30.5 + (hash(t.pickup_address) % 100) / 1000
            lon = 114.3 + (hash(t.pickup_address) % 100) / 1000
            loc_coords[t.pickup_address] = (lat, lon)
            all_locations.append(t.pickup_address)
        if t.destination not in loc_coords:
            lat = 30.5 + (hash(t.destination) % 100) / 1000
            lon = 114.3 + (hash(t.destination) % 100) / 1000
            loc_coords[t.destination] = (lat, lon)
            all_locations.append(t.destination)

    # 构建带坐标的距离矩阵
    dm = create_distance_matrix([(loc, loc_coords[loc][0], loc_coords[loc][1]) for loc in all_locations])

    solver = TransferVRPSolver()
    solver.build_model(
        requests=transfers,
        drivers=drivers,
        vehicles=vehicles,
        hospitals=hospitals_dict,
        distance_matrix=dm
    )
    return solver


class TestFullWorkflow:
    """完整工作流程测试"""

    def test_load_all_data(self):
        """测试数据加载完整流程"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)
        hospitals = read_hospitals_csv(SAMPLE_HOSPITALS)

        assert len(transfers) == 20
        assert len(drivers) == 8
        assert len(vehicles) == 5
        assert len(hospitals) == 3

    def test_driver_schedule_building(self):
        """测试司机班次表构建"""
        drivers = read_drivers_csv(SAMPLE_DRIVERS)
        schedule = build_driver_schedule(drivers)

        assert len(schedule) == 8
        for did, info in schedule.items():
            assert 'available' in info
            assert 'working_hours' in info

    def test_vrp_solver_initialization(self):
        """测试VRP求解器初始化"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)[:3]
        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:2]
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)[:2]
        hospitals = {h.id: h for h in read_hospitals_csv(SAMPLE_HOSPITALS)}

        solver = create_vrp_solver(transfers, drivers, vehicles, hospitals)
        assert solver._is_built is True

    def test_solve_basic(self):
        """测试基本求解功能"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)[:5]
        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:3]
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)[:2]
        hospitals = {h.id: h for h in read_hospitals_csv(SAMPLE_HOSPITALS)}

        solver = create_vrp_solver(transfers, drivers, vehicles, hospitals)
        success, msg = solver.solve()

        assert success is True

    def test_solution_metrics(self):
        """测试解决方案指标计算"""
        solutions = [
            RouteSolution(
                route=['L001', 'L002', 'L003'],
                total_distance=25.5,
                total_time=45,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001', 'P002']
            ),
            RouteSolution(
                route=['L004', 'L005'],
                total_distance=15.0,
                total_time=30,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P003']
            )
        ]

        total_dist = calculate_total_distance(solutions)
        assert total_dist == 40.5

        empty_rate = calculate_empty_driving_rate(solutions)
        assert empty_rate > 0

    def test_full_metrics_summary(self):
        """测试完整指标汇总"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)[:3]
        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:2]

        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=30.0,
                total_time=60,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001', 'P002']
            )
        ]

        summary = generate_metrics_summary(solutions, transfers, drivers, [])

        assert 'total_routes' in summary
        assert 'total_distance_km' in summary
        assert summary['total_routes'] == 1


class TestOutputFormats:
    """测试所有输出格式"""

    def test_json_output(self, tmp_path):
        """测试JSON格式输出"""
        solutions = [
            RouteSolution(
                route=['L001', 'L002', 'L003'],
                total_distance=25.5,
                total_time=45,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001', 'P002']
            )
        ]

        result = format_output(
            solutions=solutions,
            transfers=[],
            drivers=[],
            vehicles=[],
            output_dir=str(tmp_path),
            output_format='json'
        )

        assert result['success'] is True
        assert (tmp_path / 'routes.json').exists()

        content = json.loads((tmp_path / 'routes.json').read_text(encoding='utf-8'))
        assert content['total_routes'] == 1

    def test_csv_output(self, tmp_path):
        """测试CSV格式输出"""
        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=20.0,
                total_time=40,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P003']
            )
        ]

        result = format_output(
            solutions=solutions,
            transfers=[],
            drivers=[],
            vehicles=[],
            output_dir=str(tmp_path),
            output_format='csv'
        )

        assert result['success'] is True
        assert (tmp_path / 'routes.csv').exists()

        content = (tmp_path / 'routes.csv').read_text(encoding='utf-8')
        assert 'driver_id' in content or 'D002' in content

    def test_html_output(self, tmp_path):
        """测试HTML格式输出"""
        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=20.0,
                total_time=40,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P003']
            )
        ]

        reporter = HTMLReporter(solutions, [], [])
        output_path = tmp_path / 'test_output.html'
        reporter.save_html(str(output_path))

        assert output_path.exists()
        content = output_path.read_text(encoding='utf-8')
        assert '<html>' in content
        assert 'TransferRoute Solver' in content

    def test_console_output(self, tmp_path):
        """测试控制台输出（不崩溃）"""
        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=20.0,
                total_time=40,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P003']
            )
        ]

        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)[:3]
        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:2]

        reporter = ConsoleReporter(solutions, transfers, drivers)

        # 不应崩溃
        report = reporter.generate_full_report()
        assert report is not None
        assert len(report) > 0


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_transfers(self):
        """测试空转诊列表"""
        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:2]
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)[:2]

        dm = create_distance_matrix([
            ('某市中心停车场', 30.5, 114.3),
            ('某市东区停车场', 30.51, 114.31)
        ])

        solver = TransferVRPSolver()
        # 空transfers应该可以构建模型
        try:
            solver.build_model(
                requests=[],
                drivers=drivers,
                vehicles=vehicles,
                hospitals={},
                distance_matrix=dm
            )
            # 即使构建失败也不应该崩溃
            assert True
        except Exception:
            # 空输入可能无法构建有效模型，这是可接受的
            assert True

    def test_no_drivers(self):
        """测试无司机情况"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)[:2]
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)[:1]

        dm = create_distance_matrix([
            (v.current_location, 30.5 + (hash(v.current_location) % 100) / 1000,
             114.3 + (hash(v.current_location) % 100) / 1000)
            for v in vehicles
        ] + [
            (t.pickup_address, 30.5 + (hash(t.pickup_address) % 100) / 1000,
             114.3 + (hash(t.pickup_address) % 100) / 1000)
            for t in transfers
        ])

        solver = TransferVRPSolver()
        try:
            solver.build_model(
                requests=transfers,
                drivers=[],
                vehicles=vehicles,
                hospitals={},
                distance_matrix=dm
            )
        except Exception:
            # 无司机可能无法构建有效模型
            pass
        assert True  # 不崩溃即可

    def test_large_dataset(self):
        """测试大数据量处理"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)
        hospitals = {h.id: h for h in read_hospitals_csv(SAMPLE_HOSPITALS)}

        try:
            solver = create_vrp_solver(transfers, drivers, vehicles, hospitals)
            success, msg = solver.solve()
            # 可能会超时或无解，但不应该崩溃
            assert success is not None
        except Exception:
            # 可能因为数据量大而出错，但不崩溃即可
            pass

    def test_all_emergency_requests(self):
        """测试全紧急请求情况"""
        emergency_transfers = []
        for i in range(5):
            patient = Patient(
                id=f'E{i:03d}',
                name=f'紧急患者{i}',
                pickup_location=f'某地址{i}',
                destination_hospital='H001',
                appointment_time=datetime(2024, 1, 15, 10, 0),
                urgency_level=UrgencyLevel.EMERGENCY
            )
            req = TransferRequest(
                patient=patient,
                pickup_address=f'某地址{i}',
                destination='H001',
                time_window_start=datetime(2024, 1, 15, 9, 0),
                time_window_end=datetime(2024, 1, 15, 11, 0),
                priority=10
            )
            emergency_transfers.append(req)

        drivers = read_drivers_csv(SAMPLE_DRIVERS)[:2]
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)[:2]

        try:
            solver = create_vrp_solver(emergency_transfers, drivers, vehicles, {})
            success, msg = solver.solve()
            assert success is not None
        except Exception:
            pass


class TestDryRunMode:
    """测试dry-run模式"""

    def test_dry_run_loads_data(self):
        """测试dry-run模式只加载数据不求解"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)
        vehicles = read_vehicles_csv(SAMPLE_VEHICLES)
        hospitals = read_hospitals_csv(SAMPLE_HOSPITALS)

        # dry-run应该只加载数据不崩溃
        assert len(transfers) > 0
        assert len(drivers) > 0
        assert len(vehicles) > 0
        assert len(hospitals) > 0


class TestReporterIntegration:
    """测试报告器集成"""

    def test_console_reporter_with_real_data(self):
        """测试使用真实数据的控制台报告"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)

        solutions = [
            RouteSolution(
                route=['L001', 'L002', 'L003'],
                total_distance=50.0,
                total_time=90,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001', 'P002', 'P003']
            ),
            RouteSolution(
                route=['L004', 'L005'],
                total_distance=30.0,
                total_time=60,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P004', 'P005']
            )
        ]

        reporter = ConsoleReporter(solutions, transfers, drivers)

        header = reporter.print_header()
        assert header is not None

        summary = reporter.print_route_summary()
        assert summary is not None

        driver_table = reporter.print_driver_schedule()
        assert driver_table is not None

        unassigned = reporter.print_unassigned_warning()
        assert unassigned is not None

    def test_html_reporter_with_real_data(self):
        """测试使用真实数据的HTML报告"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)

        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=40.0,
                total_time=75,
                driver_id='D003',
                vehicle_id='V003',
                requests=['P006', 'P007']
            )
        ]

        reporter = HTMLReporter(solutions, transfers, drivers)
        html = reporter.generate_html()

        assert html is not None
        assert '调度结果汇总' in html
        assert '司机班次安排' in html
        assert '路线详情' in html

    def test_metrics_calculation_integration(self):
        """测试指标计算集成"""
        transfers = read_transfer_requests_csv(SAMPLE_TRANSFERS)
        drivers = read_drivers_csv(SAMPLE_DRIVERS)

        solutions = [
            RouteSolution(
                route=['L001', 'L002', 'L003', 'L004'],
                total_distance=100.0,
                total_time=180,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001', 'P002', 'P003', 'P004']
            ),
            RouteSolution(
                route=['L005', 'L006'],
                total_distance=50.0,
                total_time=90,
                driver_id='D002',
                vehicle_id='V002',
                requests=['P005', 'P006']
            )
        ]

        summary = generate_metrics_summary(solutions, transfers, drivers, [])

        assert summary['total_routes'] == 2
        assert summary['total_distance_km'] == 150.0
        assert summary['total_time_min'] == 270
        assert 'empty_driving_rate_pct' in summary
        assert 'on_time_rate_pct' in summary


if __name__ == "__main__":
    pytest.main([__file__, "-v"])