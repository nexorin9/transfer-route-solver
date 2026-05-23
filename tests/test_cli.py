"""CLI单元测试"""

import pytest
import sys
import argparse
from pathlib import Path
from datetime import datetime
from io import StringIO

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from cli import (
    add_arguments,
    parse_args,
    validate_args,
    setup_logging,
    version_info,
    load_config,
    output_json,
    output_csv,
    format_output
)
from models import RouteSolution, Driver


class TestArgumentParsing:
    """测试命令行参数解析"""

    def test_add_arguments(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        # 验证所有必需参数存在
        args = parser.parse_args([
            '--input', 'data/transfers.csv',
            '--drivers', 'data/drivers.csv',
            '--vehicles', 'data/vehicles.csv',
            '--hospitals', 'data/hospitals.csv'
        ])
        assert args.input == 'data/transfers.csv'
        assert args.drivers == 'data/drivers.csv'
        assert args.vehicles == 'data/vehicles.csv'
        assert args.hospitals == 'data/hospitals.csv'

    def test_default_values(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        args = parser.parse_args([
            '--input', 'data/transfers.csv',
            '--drivers', 'data/drivers.csv',
            '--vehicles', 'data/vehicles.csv',
            '--hospitals', 'data/hospitals.csv'
        ])
        assert args.output == 'output'
        assert args.format == 'console'
        assert args.verbose is False
        assert args.dry_run is False

    def test_optional_arguments(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        args = parser.parse_args([
            '--input', 'data/transfers.csv',
            '--drivers', 'data/drivers.csv',
            '--vehicles', 'data/vehicles.csv',
            '--hospitals', 'data/hospitals.csv',
            '--output', '/custom/output',
            '--format', 'json',
            '--verbose',
            '--dry-run'
        ])
        assert args.output == '/custom/output'
        assert args.format == 'json'
        assert args.verbose is True
        assert args.dry_run is True

    def test_format_choices(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        # 测试有效格式
        for fmt in ['json', 'csv', 'console', 'html']:
            args = parser.parse_args([
                '--input', 'data/transfers.csv',
                '--drivers', 'data/drivers.csv',
                '--vehicles', 'data/vehicles.csv',
                '--hospitals', 'data/hospitals.csv',
                '--format', fmt
            ])
            assert args.format == fmt

    def test_version_flag(self, capsys):
        original_argv = sys.argv
        sys.argv = ['test', '--version']
        try:
            result = parse_args()
            # --version 时返回 None
            assert result is None
        finally:
            sys.argv = original_argv


class TestValidateArgs:
    """测试参数验证"""

    def test_missing_file(self, tmp_path):
        parser = argparse.ArgumentParser()
        add_arguments(parser)

        # 创建不存在的文件路径
        args = parser.parse_args([
            '--input', str(tmp_path / 'nonexistent.csv'),
            '--drivers', str(tmp_path / 'drivers.csv'),
            '--vehicles', str(tmp_path / 'vehicles.csv'),
            '--hospitals', str(tmp_path / 'hospitals.csv')
        ])

        # 应该报错退出
        with pytest.raises(SystemExit) as exc_info:
            validate_args(args)
        assert exc_info.value.code == 1

    def test_all_files_exist(self, tmp_path):
        # 创建临时文件
        (tmp_path / 'transfers.csv').write_text('test')
        (tmp_path / 'drivers.csv').write_text('test')
        (tmp_path / 'vehicles.csv').write_text('test')
        (tmp_path / 'hospitals.csv').write_text('test')

        parser = argparse.ArgumentParser()
        add_arguments(parser)

        args = parser.parse_args([
            '--input', str(tmp_path / 'transfers.csv'),
            '--drivers', str(tmp_path / 'drivers.csv'),
            '--vehicles', str(tmp_path / 'vehicles.csv'),
            '--hospitals', str(tmp_path / 'hospitals.csv')
        ])

        # 不应该抛出异常
        validate_args(args)


class TestVersionInfo:
    """测试版本信息输出"""

    def test_version_output(self, capsys):
        version_info()
        captured = capsys.readouterr()
        assert 'TransferRoute Solver' in captured.out
        assert 'v0.1.0' in captured.out


class TestLoadConfig:
    """测试配置加载"""

    def test_load_nonexistent_config(self, tmp_path):
        result = load_config(str(tmp_path / 'nonexistent.json'))
        assert result == {}

    def test_load_invalid_json(self, tmp_path):
        config_file = tmp_path / 'invalid.json'
        config_file.write_text('{invalid json}')

        result = load_config(str(config_file))
        assert result == {}

    def test_load_valid_config(self, tmp_path):
        config_file = tmp_path / 'config.json'
        config_file.write_text('{"time_limit": 120, "metaheuristic": "TABU_SEARCH"}')

        result = load_config(str(config_file))
        assert result['time_limit'] == 120
        assert result['metaheuristic'] == 'TABU_SEARCH'


class TestOutputFormats:
    """测试输出格式"""

    def test_output_json(self, tmp_path):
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

        result = output_json(solutions, tmp_path)
        assert result['success'] is True

        json_file = tmp_path / 'routes.json'
        assert json_file.exists()

    def test_output_csv(self, tmp_path):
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

        result = output_csv(solutions, tmp_path)
        assert result['success'] is True

        csv_file = tmp_path / 'routes.csv'
        assert csv_file.exists()

    def test_empty_solutions_json(self, tmp_path):
        solutions = []
        result = output_json(solutions, tmp_path)
        assert result['success'] is True

        json_file = tmp_path / 'routes.json'
        content = json_file.read_text()
        assert '"total_routes": 0' in content

    def test_empty_solutions_csv(self, tmp_path):
        solutions = []
        result = output_csv(solutions, tmp_path)
        assert result['success'] is True


class TestFormatOutput:
    """测试format_output函数"""

    def test_format_output_console(self, tmp_path):
        solutions = []
        transfers = []
        drivers = []
        vehicles = []

        result = format_output(
            solutions=solutions,
            transfers=transfers,
            drivers=drivers,
            vehicles=vehicles,
            output_dir=str(tmp_path),
            output_format='console'
        )
        # 控制台输出可能失败因为没有solutions
        # 但不应该崩溃

    def test_format_output_json(self, tmp_path):
        solutions = [
            RouteSolution(
                route=['L001', 'L002'],
                total_distance=10.0,
                total_time=20,
                driver_id='D001',
                vehicle_id='V001',
                requests=['P001']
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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])