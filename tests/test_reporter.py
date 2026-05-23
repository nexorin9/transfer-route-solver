"""报告生成器单元测试"""

import pytest
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from reporter import (
    ConsoleReporter,
    HTMLReporter,
    calculate_total_distance,
    calculate_total_time,
    calculate_empty_driving_rate,
    calculate_driver_utilization,
    calculate_on_time_rate,
    calculate_parking_wait_time,
    generate_metrics_summary,
    print_metrics_summary
)
from models import (
    RouteSolution, TransferRequest, Patient, Driver, Hospital, UrgencyLevel, VehicleStatus
)

# 导入Rich Console用于测试
try:
    from rich.console import Console
except ImportError:
    Console = None


def create_mock_solutions():
    """创建模拟路线解决方案"""
    return [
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


def create_mock_drivers():
    """创建模拟司机列表"""
    return [
        Driver(
            id='D001',
            name='王师傅',
            shift_start=datetime(2024, 1, 15, 6, 0),
            shift_end=datetime(2024, 1, 15, 14, 0),
            vehicle_id='V001',
            max_driving_hours=8.0
        ),
        Driver(
            id='D002',
            name='李师傅',
            shift_start=datetime(2024, 1, 15, 8, 0),
            shift_end=datetime(2024, 1, 15, 16, 0),
            vehicle_id='V002',
            max_driving_hours=8.0
        )
    ]


def create_mock_transfers():
    """创建模拟转诊请求列表"""
    return [
        TransferRequest(
            patient=Patient(
                id='P001',
                name='张三',
                pickup_location='某区某街道123号',
                destination_hospital='H001',
                appointment_time=datetime(2024, 1, 15, 9, 0),
                urgency_level=UrgencyLevel.NORMAL
            ),
            pickup_address='某区某街道123号',
            destination='H001',
            time_window_start=datetime(2024, 1, 15, 8, 0),
            time_window_end=datetime(2024, 1, 15, 10, 0),
            priority=0,
            is_assigned=False
        ),
        TransferRequest(
            patient=Patient(
                id='P002',
                name='李四',
                pickup_location='某市某区456号',
                destination_hospital='H002',
                appointment_time=datetime(2024, 1, 15, 10, 30),
                urgency_level=UrgencyLevel.URGENT
            ),
            pickup_address='某市某区456号',
            destination='H002',
            time_window_start=datetime(2024, 1, 15, 9, 30),
            time_window_end=datetime(2024, 1, 15, 11, 30),
            priority=1,
            is_assigned=False
        )
    ]


def create_mock_hospitals():
    """创建模拟医院列表"""
    return [
        Hospital(
            id='H001',
            name='市第一人民医院',
            location='市中心路123号',
            parking_capacity=50,
            parking_availability={'morning': 20, 'afternoon': 10}
        ),
        Hospital(
            id='H002',
            name='市第二人民医院',
            location='东区中心路456号',
            parking_capacity=30,
            parking_availability={'morning': 5, 'afternoon': 2}
        )
    ]


class TestConsoleReporter:
    """测试ConsoleReporter类"""

    def test_init(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        assert reporter.solutions == solutions
        assert reporter.transfers == transfers
        assert reporter.drivers == drivers

    def test_print_header(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        panel = reporter.print_header()
        assert panel is not None

    def test_print_route_summary(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        table = reporter.print_route_summary()
        assert table is not None

        # 验证总路线数 - 通过console capture获取实际渲染内容
        console = Console()
        with console.capture() as capture:
            console.print(table)
        table_str = capture.get()

        # 检查table内容
        assert '总路线数' in table_str or '2' in table_str

    def test_print_driver_schedule(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        table = reporter.print_driver_schedule()
        assert table is not None

    def test_print_unassigned_warning(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        result = reporter.print_unassigned_warning()
        assert result is not None

    def test_print_success_message(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        panel = reporter.print_success_message(2, 40.5, 75)
        assert panel is not None

    def test_generate_full_report(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        report = reporter.generate_full_report()
        assert report is not None
        assert len(report) > 0
        assert 'TransferRoute Solver' in report

    def test_empty_solutions(self):
        solutions = []
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = ConsoleReporter(solutions, transfers, drivers)
        table = reporter.print_route_summary()
        assert table is not None


class TestHTMLReporter:
    """测试HTMLReporter类"""

    def test_init(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        assert reporter.solutions == solutions
        assert reporter.transfers == transfers
        assert reporter.drivers == drivers

    def test_generate_html(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        html = reporter.generate_html()
        assert html is not None
        assert len(html) > 0
        assert '<html>' in html
        assert '</html>' in html
        assert 'TransferRoute Solver' in html

    def test_html_contains_sections(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        html = reporter.generate_html()

        # 验证包含各部分
        assert '调度结果汇总' in html
        assert '司机班次安排' in html
        assert '路线详情' in html
        assert '未分配转诊请求' in html

    def test_save_html(self, tmp_path):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        output_path = tmp_path / 'test_report.html'

        reporter.save_html(str(output_path))
        assert output_path.exists()

        # 验证文件内容
        content = output_path.read_text(encoding='utf-8')
        assert 'TransferRoute Solver' in content
        assert '<html>' in content

    def test_calculate_empty_driving_rate(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        rate = reporter._calculate_empty_driving_rate()
        assert rate > 0

    def test_render_summary(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        total_distance = sum(s.total_distance for s in solutions)
        total_time = sum(s.total_time for s in solutions)
        empty_rate = 15.0

        summary_html = reporter._render_summary(2, total_distance, total_time, empty_rate)
        assert '调度结果汇总' in summary_html
        assert f'{total_distance}' in summary_html

    def test_render_driver_table(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        table_html = reporter._render_driver_table()
        assert '司机班次安排' in table_html
        assert '王师傅' in table_html
        assert '李师傅' in table_html

    def test_render_route_map(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        map_html = reporter._render_route_map()
        assert '路线详情' in map_html
        assert '路线 1' in map_html or 'L001' in map_html

    def test_render_unassigned_list(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()

        reporter = HTMLReporter(solutions, transfers, drivers)
        unassigned_html = reporter._render_unassigned_list()
        assert '未分配转诊请求' in unassigned_html


class TestMetricsCalculation:
    """测试指标计算函数"""

    def test_calculate_total_distance(self):
        solutions = create_mock_solutions()
        total = calculate_total_distance(solutions)
        assert total == 40.5  # 25.5 + 15.0

    def test_calculate_total_distance_empty(self):
        solutions = []
        total = calculate_total_distance(solutions)
        assert total == 0.0

    def test_calculate_total_time(self):
        solutions = create_mock_solutions()
        total = calculate_total_time(solutions)
        assert total == 75  # 45 + 30

    def test_calculate_total_time_empty(self):
        solutions = []
        total = calculate_total_time(solutions)
        assert total == 0.0

    def test_calculate_empty_driving_rate(self):
        solutions = create_mock_solutions()
        rate = calculate_empty_driving_rate(solutions)
        assert rate > 0
        assert rate <= 100

    def test_calculate_empty_driving_rate_empty(self):
        solutions = []
        rate = calculate_empty_driving_rate(solutions)
        assert rate == 0.0

    def test_calculate_driver_utilization(self):
        solutions = create_mock_solutions()
        drivers = create_mock_drivers()
        utilization = calculate_driver_utilization(solutions, drivers)

        assert 'D001' in utilization
        assert 'D002' in utilization
        # D001 有路线，D002 有路线
        assert utilization['D001'] > 0
        assert utilization['D002'] > 0

    def test_calculate_driver_utilization_no_drivers(self):
        solutions = create_mock_solutions()
        drivers = []
        utilization = calculate_driver_utilization(solutions, drivers)
        assert len(utilization) == 0

    def test_calculate_on_time_rate(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        rate = calculate_on_time_rate(solutions, transfers)
        assert rate >= 0

    def test_calculate_on_time_rate_no_transfers(self):
        solutions = create_mock_solutions()
        transfers = []
        rate = calculate_on_time_rate(solutions, transfers)
        assert rate == 0.0

    def test_calculate_parking_wait_time(self):
        solutions = create_mock_solutions()
        hospitals = create_mock_hospitals()
        wait_times = calculate_parking_wait_time(solutions, hospitals)
        assert isinstance(wait_times, dict)

    def test_calculate_parking_wait_time_no_hospitals(self):
        solutions = create_mock_solutions()
        hospitals = []
        wait_times = calculate_parking_wait_time(solutions, hospitals)
        assert isinstance(wait_times, dict)


class TestGenerateMetricsSummary:
    """测试指标汇总生成"""

    def test_generate_metrics_summary(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()
        hospitals = create_mock_hospitals()

        summary = generate_metrics_summary(solutions, transfers, drivers, hospitals)

        assert 'total_routes' in summary
        assert 'total_distance_km' in summary
        assert 'total_time_min' in summary
        assert 'empty_driving_rate_pct' in summary
        assert 'on_time_rate_pct' in summary
        assert 'assignment_rate_pct' in summary

        assert summary['total_routes'] == 2
        assert summary['total_distance_km'] == 40.5
        assert summary['total_time_min'] == 75

    def test_generate_metrics_summary_empty(self):
        solutions = []
        transfers = []
        drivers = []
        hospitals = []

        summary = generate_metrics_summary(solutions, transfers, drivers, hospitals)

        assert summary['total_routes'] == 0
        assert summary['total_distance_km'] == 0
        assert summary['total_time_min'] == 0


class TestPrintMetricsSummary:
    """测试指标汇总打印"""

    def test_print_metrics_summary(self):
        solutions = create_mock_solutions()
        transfers = create_mock_transfers()
        drivers = create_mock_drivers()
        hospitals = create_mock_hospitals()

        output = print_metrics_summary(solutions, transfers, drivers, hospitals)

        assert output is not None
        assert len(output) > 0
        assert '统计指标汇总' in output
        assert '总行驶距离' in output
        assert '总行驶时间' in output

    def test_print_metrics_summary_empty(self):
        solutions = []
        transfers = []
        drivers = []
        hospitals = []

        output = print_metrics_summary(solutions, transfers, drivers, hospitals)

        assert output is not None
        assert '统计指标汇总' in output


if __name__ == "__main__":
    pytest.main([__file__, "-v"])