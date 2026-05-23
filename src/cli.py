"""CLI命令行入口模块"""

import argparse
import csv
import sys
import logging
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

try:
    from . import data_adapter
    from .vrp_engine import TransferVRPSolver
    from .models import SolverConfig, DistanceMatrix
    from .distance_matrix import DistanceMatrixGenerator, load_location_cache
    from .reporter import ConsoleReporter, HTMLReporter
    from .exceptions import (
        TransferRouteException, DataNotFoundError, ValidationError,
        SolverError, SolverTimeoutError, NoSolutionError, ModelBuildError,
        OutputError, cli_exception_handler
    )
except ImportError:
    import data_adapter
    from vrp_engine import TransferVRPSolver
    from models import SolverConfig, DistanceMatrix
    from distance_matrix import DistanceMatrixGenerator, load_location_cache
    from reporter import ConsoleReporter, HTMLReporter
    from exceptions import (
        TransferRouteException, DataNotFoundError, ValidationError,
        SolverError, SolverTimeoutError, NoSolutionError, ModelBuildError,
        cli_exception_handler
    )


# 全局日志器
logger = logging.getLogger(__name__)


def main() -> int:
    """主入口函数"""
    args = parse_args()
    if args is None:
        # --version 时 parse_args 返回 None，此时直接退出
        return 0

    # 处理特殊参数
    if getattr(args, 'validate_only', False):
        return validate_data_files(args)

    validate_args(args)
    setup_logging(args)

    # 加载配置（如果提供）
    config = load_config(args.config)

    # 执行主流程
    success, message = run(
        input_file=args.input,
        drivers_file=args.drivers,
        vehicles_file=args.vehicles,
        hospitals_file=args.hospitals,
        output_dir=args.output,
        output_format=args.format,
        dry_run=args.dry_run,
        config=config
    )

    if success:
        logger.info(f"执行完成: {message}")
        return 0
    else:
        logger.error(f"执行失败: {message}")
        return 1


def load_config(config_path: Optional[str]) -> Dict[str, Any]:
    """加载配置文件

    参数：
        config_path: 配置文件路径（可选）

    返回：
        配置字典
    """
    if config_path is None:
        return {}

    config_file = Path(config_path)
    if not config_file.exists():
        logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        return {}

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        logger.info(f"已加载配置文件: {config_path}")
        return config
    except Exception as e:
        logger.warning(f"配置文件解析失败: {e}，使用默认配置")
        return {}


def run(input_file: str, drivers_file: str, vehicles_file: str,
        hospitals_file: str, output_dir: str = "output",
        output_format: str = "console", dry_run: bool = False,
        config: Optional[Dict[str, Any]] = None) -> tuple:
    """主流程编排：数据加载→求解→输出

    参数：
        input_file: 转诊记录CSV文件路径
        drivers_file: 司机班次CSV文件路径
        vehicles_file: 车辆信息CSV文件路径
        hospitals_file: 医院信息CSV文件路径
        output_dir: 输出目录路径
        output_format: 输出格式（json/csv/console/html）
        dry_run: 是否只验证数据不求解
        config: 配置字典

    返回：
        (success, message) 元组
    """
    logger.info("=" * 50)
    logger.info("TransferRoute Solver - 转诊车辆调度优化器")
    logger.info("=" * 50)

    try:
        # Step 1: 加载所有数据
        logger.info("正在加载数据...")
        load_result = load_all_data(input_file, drivers_file, vehicles_file, hospitals_file)
        if not load_result["success"]:
            raise DataNotFoundError(input_file, "转诊记录")

        transfers = load_result["transfers"]
        drivers = load_result["drivers"]
        vehicles = load_result["vehicles"]
        hospitals = load_result["hospitals"]
        location_cache = load_result["location_cache"]

        logger.info(f"加载完成: {len(transfers)}条转诊记录, {len(drivers)}名司机, {len(vehicles)}辆车, {len(hospitals)}家医院")

        # 打印数据摘要
        summary = data_adapter.get_transfer_summary(transfers)
        logger.info(f"转诊记录摘要: 总计{summary['total_requests']}条, "
                   f"普通{summary['normal']}条, 紧急{summary['urgent']}条, 急诊{summary['emergency']}条")

        # dry_run 模式：只验证数据不求解
        if dry_run:
            logger.info("Dry-run 模式：数据验证通过，跳过求解")
            return True, "数据验证通过"

        # Step 2: 构建距离矩阵
        logger.info("正在构建距离矩阵...")
        dist_result = build_distance_matrix_from_data(transfers, hospitals, location_cache)
        if not dist_result["success"]:
            raise ValidationError("distance_matrix", dist_result.get("message"), "矩阵构建失败")

        distance_matrix = dist_result["distance_matrix"]
        logger.info(f"距离矩阵构建完成: {len(distance_matrix.locations)}个地点")

        # Step 3: 执行VRP求解
        logger.info("正在构建VRP模型...")
        solve_result = execute_solve(transfers, drivers, vehicles, hospitals, distance_matrix, config)
        if not solve_result["success"]:
            raise SolverError(solve_result["message"], "SOLVE_ERROR")

        solutions = solve_result["solutions"]
        solver_stats = solve_result["stats"]

        logger.info(f"求解完成: {len(solutions)}条路线")
        logger.info(f"总距离: {sum(s.total_distance for s in solutions):.2f}km, "
                   f"总时间: {sum(s.total_time for s in solutions):.0f}分钟")

        # Step 4: 格式化输出
        logger.info(f"正在输出结果 (格式: {output_format})...")
        output_result = format_output(
            solutions=solutions,
            transfers=transfers,
            drivers=drivers,
            vehicles=vehicles,
            output_dir=output_dir,
            output_format=output_format
        )

        if not output_result["success"]:
            raise OutputError(output_dir, output_result["message"])

        logger.info("=" * 50)
        logger.info(f"执行成功！结果已保存到: {output_dir}")
        logger.info("=" * 50)

        return True, f"成功生成{len(solutions)}条调度路线"

    except DataNotFoundError as e:
        logger.error(f"数据文件未找到: {e.file_path}")
        return False, f"数据文件未找到: {e.file_type} - {e.file_path}"
    except ValidationError as e:
        logger.error(f"数据验证失败: {e.message}")
        return False, f"数据验证失败: {e.field} - {e.reason}"
    except SolverTimeoutError as e:
        logger.error(f"求解超时: {e.time_limit}秒")
        return False, f"求解超时: 超过设定时间 {e.time_limit} 秒，请尝试增加求解时间或减少请求数量"
    except NoSolutionError as e:
        logger.error(f"求解无解: {e.reason}")
        return False, f"求解无解: {e.reason}，建议检查约束条件是否过于严格"
    except ModelBuildError as e:
        logger.error(f"模型构建失败: {e.message}")
        return False, f"模型构建失败: {e.message}，请检查输入数据格式"
    except SolverError as e:
        logger.error(f"求解器错误: {e.message}")
        return False, f"求解器错误: {e.message}"
    except TransferRouteException as e:
        logger.error(f"转诊调度异常: {e.message}")
        return False, f"转诊调度异常: {e.message}"
    except Exception as e:
        logger.error(f"执行过程中发生异常: {e}")
        return False, f"执行异常: {str(e)}"


def load_all_data(input_file: str, drivers_file: str,
                  vehicles_file: str, hospitals_file: str) -> Dict[str, Any]:
    """加载所有输入数据

    参数：
        input_file: 转诊记录CSV路径
        drivers_file: 司机班次CSV路径
        vehicles_file: 车辆信息CSV路径
        hospitals_file: 医院信息CSV路径

    返回：
        包含所有加载数据的字典
    """
    try:
        # 加载转诊记录
        transfers = data_adapter.read_transfer_requests_csv(input_file)
        if not transfers:
            return {"success": False, "message": "转诊记录为空"}

        # 加载司机班次
        drivers = data_adapter.read_drivers_csv(drivers_file)
        if not drivers:
            return {"success": False, "message": "司机班次为空"}

        # 加载车辆信息
        vehicles = data_adapter.read_vehicles_csv(vehicles_file)
        if not vehicles:
            return {"success": False, "message": "车辆信息为空"}

        # 加载医院信息
        hospitals_list = data_adapter.read_hospitals_csv(hospitals_file)
        hospitals = {h.id: h for h in hospitals_list}
        if not hospitals:
            return {"success": False, "message": "医院信息为空"}

        # 加载地点经纬度缓存（尝试多个可能的位置）
        location_cache = {}
        possible_locations = [
            Path(input_file).parent / "sample_locations.json",
            Path(input_file).parent.parent / "data" / "sample_locations.json",
            Path("data") / "sample_locations.json",
        ]
        for loc_path in possible_locations:
            if loc_path.exists():
                location_cache = load_location_cache(str(loc_path))
                logger.debug(f"已加载地点缓存: {loc_path}")
                break

        return {
            "success": True,
            "transfers": transfers,
            "drivers": drivers,
            "vehicles": vehicles,
            "hospitals": hospitals,
            "location_cache": location_cache
        }

    except FileNotFoundError as e:
        return {"success": False, "message": f"数据文件不存在: {e}"}
    except Exception as e:
        return {"success": False, "message": f"数据加载失败: {str(e)}"}


def build_distance_matrix_from_data(transfers: List, hospitals: Dict,
                                    location_cache: Dict) -> Dict[str, Any]:
    """从加载的数据构建距离矩阵

    参数：
        transfers: 转诊请求列表
        hospitals: 医院字典
        location_cache: 地点经纬度缓存

    返回：
        包含距离矩阵的字典
    """
    try:
        # 创建距离矩阵生成器
        generator = DistanceMatrixGenerator(avg_speed=40.0)

        # 添加医院地点
        for hospital_id, hospital in hospitals.items():
            if hospital_id in location_cache:
                lat, lon = location_cache[hospital_id]
                generator.add_location(hospital_id, lat, lon)
            elif hospital.location in location_cache:
                lat, lon = location_cache[hospital.location]
                generator.add_location(hospital_id, lat, lon)

        # 添加转诊请求的接送地点
        for req in transfers:
            # 接诊地址
            pickup = req.pickup_address
            if pickup in location_cache and pickup not in generator.location_index:
                lat, lon = location_cache[pickup]
                generator.add_location(pickup, lat, lon)

            # 目的地医院（已在医院字典中处理）
            dest = req.destination
            if dest in location_cache and dest not in generator.location_index:
                lat, lon = location_cache[dest]
                generator.add_location(dest, lat, lon)

        # 构建矩阵
        if len(generator.locations) < 2:
            return {"success": False, "message": "地点数量不足，无法构建距离矩阵"}

        generator.build()

        # 转换为 DistanceMatrix 模型
        distance_matrix = generator.to_distance_matrix_model()

        return {
            "success": True,
            "distance_matrix": distance_matrix,
            "locations": generator.locations
        }

    except Exception as e:
        return {"success": False, "message": f"距离矩阵构建失败: {str(e)}"}


def execute_solve(transfers: List, drivers: List, vehicles: List,
                  hospitals: Dict, distance_matrix: DistanceMatrix,
                  config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """执行VRP求解

    参数：
        transfers: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        hospitals: 医院字典
        distance_matrix: 距离矩阵
        config: 配置字典

    返回：
        包含求解结果的字典
    """
    try:
        # 获取求解器配置
        solver_config = SolverConfig()
        if config:
            if "time_limit" in config:
                solver_config.time_limit = config["time_limit"]
            if "metaheuristic" in config:
                solver_config.metaheuristic = config["metaheuristic"]
            if "parallel_search" in config:
                solver_config.parallel_search = config["parallel_search"]

        # 创建求解器
        solver = TransferVRPSolver(config=solver_config)

        # 构建模型
        success = solver.build_model(
            requests=transfers,
            drivers=drivers,
            vehicles=vehicles,
            hospitals=hospitals,
            distance_matrix=distance_matrix
        )

        if not success:
            return {"success": False, "message": "VRP模型构建失败"}

        # 执行求解
        solve_success, message = solver.solve()
        if not solve_success:
            return {"success": False, "message": f"求解失败: {message}"}

        # 解析解决方案
        solutions = solver.parse_solution()

        # 获取求解统计
        stats = solver.log_solver_stats()

        return {
            "success": True,
            "solutions": solutions,
            "stats": stats,
            "message": "求解成功"
        }

    except Exception as e:
        return {"success": False, "message": f"求解过程异常: {str(e)}"}


def format_output(solutions: List, transfers: List, drivers: List,
                 vehicles: List, output_dir: str,
                 output_format: str) -> Dict[str, Any]:
    """格式化输出结果

    参数：
        solutions: 路线解决方案列表
        transfers: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        output_dir: 输出目录路径
        output_format: 输出格式

    返回：
        包含输出结果的字典
    """
    try:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        if output_format == "json":
            return output_json(solutions, output_path)
        elif output_format == "csv":
            return output_csv(solutions, output_path)
        elif output_format == "html":
            return output_html(solutions, transfers, drivers, vehicles, output_path)
        else:  # console
            return output_console(solutions, transfers, drivers, output_path)

    except Exception as e:
        return {"success": False, "message": f"输出失败: {str(e)}"}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """定义命令行参数"""
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="转诊记录CSV文件路径（必需）"
    )
    parser.add_argument(
        "--drivers", "-d",
        required=True,
        help="司机班次CSV文件路径（必需）"
    )
    parser.add_argument(
        "--vehicles", "-v",
        required=True,
        help="车辆信息CSV文件路径（必需）"
    )
    parser.add_argument(
        "--hospitals", "-H",
        required=True,
        help="医院信息CSV文件路径（必需）"
    )
    parser.add_argument(
        "--output", "-o",
        default="output",
        help="输出目录路径（默认: output）"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["json", "csv", "console", "html"],
        default="console",
        help="输出格式（默认: console）"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="开启详细日志输出"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只验证数据，不执行求解"
    )
    parser.add_argument(
        "--config",
        help="配置文件路径（可选）"
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="输出版本信息"
    )
    parser.add_argument(
        "--examples",
        action="store_true",
        help="显示使用示例"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="验证数据文件格式"
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="显示默认配置"
    )


def parse_args() -> Optional[argparse.Namespace]:
    """解析命令行参数"""
    # 首先检查是否有 --version 参数，优先处理
    if "--version" in sys.argv or "-V" in sys.argv:
        version_info()
        return None

    # 检查特殊参数（不执行完整流程）
    if "--examples" in sys.argv:
        show_examples()
        return None
    if "--show-config" in sys.argv:
        show_default_config()
        return None

    parser = argparse.ArgumentParser(
        prog="transfer-route-solver",
        description="转诊车辆调度优化器 - 用OR-Tools实现医共体转诊患者车辆接送路径优化",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.cli --input data/transfers.csv --drivers data/drivers.csv \\
                   --vehicles data/vehicles.csv --hospitals data/hospitals.csv

  python -m src.cli -i data/transfers.csv -d data/drivers.csv \\
                   -v data/vehicles.csv -H data/hospitals.csv -f json -o output/

  python -m src.cli --input data/transfers.csv --drivers data/drivers.csv \\
                   --vehicles data/vehicles.csv --hospitals data/hospitals.csv \\
                   --verbose --dry-run
        """
    )

    add_arguments(parser)
    args = parser.parse_args()

    # 添加标记属性
    args.validate_only = "--validate" in sys.argv
    return args


def validate_args(args: argparse.Namespace) -> None:
    """验证必要参数存在"""
    errors = []

    input_path = Path(args.input)
    if not input_path.exists():
        errors.append(f"转诊记录文件不存在: {args.input}")

    drivers_path = Path(args.drivers)
    if not drivers_path.exists():
        errors.append(f"司机班次文件不存在: {args.drivers}")

    vehicles_path = Path(args.vehicles)
    if not vehicles_path.exists():
        errors.append(f"车辆信息文件不存在: {args.vehicles}")

    hospitals_path = Path(args.hospitals)
    if not hospitals_path.exists():
        errors.append(f"医院信息文件不存在: {args.hospitals}")

    if errors:
        for err in errors:
            print(f"错误: {err}", file=sys.stderr)
        sys.exit(1)


def setup_logging(args: argparse.Namespace) -> None:
    """配置日志输出"""
    if args.verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(sys.stderr)
        ]
    )

    # 确保输出目录存在
    output_path = Path(args.output)
    if not output_path.exists():
        output_path.mkdir(parents=True, exist_ok=True)


def validate_data_files(args: argparse.Namespace) -> int:
    """验证数据文件格式"""
    print("=" * 50)
    print("TransferRoute Solver - 数据文件验证")
    print("=" * 50)

    errors = []
    warnings = []

    # 检查转诊记录
    input_path = Path(args.input)
    if not input_path.exists():
        errors.append(f"转诊记录文件不存在: {args.input}")
    else:
        try:
            transfers = data_adapter.read_transfer_requests_csv(str(input_path))
            print(f"[OK] 转诊记录: {len(transfers)}条记录")
        except Exception as e:
            errors.append(f"转诊记录解析失败: {e}")

    # 检查司机班次
    drivers_path = Path(args.drivers)
    if not drivers_path.exists():
        errors.append(f"司机班次文件不存在: {args.drivers}")
    else:
        try:
            drivers = data_adapter.read_drivers_csv(str(drivers_path))
            print(f"[OK] 司机班次: {len(drivers)}条记录")
        except Exception as e:
            errors.append(f"司机班次解析失败: {e}")

    # 检查车辆信息
    vehicles_path = Path(args.vehicles)
    if not vehicles_path.exists():
        errors.append(f"车辆信息文件不存在: {args.vehicles}")
    else:
        try:
            vehicles = data_adapter.read_vehicles_csv(str(vehicles_path))
            print(f"[OK] 车辆信息: {len(vehicles)}条记录")
        except Exception as e:
            errors.append(f"车辆信息解析失败: {e}")

    # 检查医院信息
    hospitals_path = Path(args.hospitals)
    if not hospitals_path.exists():
        errors.append(f"医院信息文件不存在: {args.hospitals}")
    else:
        try:
            hospitals = data_adapter.read_hospitals_csv(str(hospitals_path))
            print(f"[OK] 医院信息: {len(hospitals)}条记录")
        except Exception as e:
            errors.append(f"医院信息解析失败: {e}")

    print("=" * 50)
    if errors:
        for err in errors:
            print(f"[ERROR] {err}")
        print("验证失败，请检查数据文件")
        return 1
    else:
        print("所有数据文件验证通过！")
        return 0


def show_examples() -> None:
    """显示使用示例"""
    print("""
TransferRoute Solver 使用示例
=============================

1. 基本调度优化
--------------
python -m src.cli \\
  --input data/sample_transfers.csv \\
  --drivers data/sample_drivers.csv \\
  --vehicles data/sample_vehicles.csv \\
  --hospitals data/sample_hospitals.csv

2. 输出JSON格式
--------------
python -m src.cli -i data/transfers.csv -d data/drivers.csv \\
                 -v data/vehicles.csv -H data/hospitals.csv \\
                 -f json -o output/

3. 验证数据文件（不求解）
------------------------
python -m src.cli --validate \\
  --input data/sample_transfers.csv \\
  --drivers data/sample_drivers.csv \\
  --vehicles data/sample_vehicles.csv \\
  --hospitals data/sample_hospitals.csv

4. 仅验证数据格式
-----------------
python -m src.cli --dry-run --input data/sample_transfers.csv

5. HTML可视化报告
-----------------
python -m src.cli -i data/transfers.csv -d data/drivers.csv \\
                 -v data/vehicles.csv -H data/hospitals.csv \\
                 -f html -o output/report.html

6. 详细日志模式
---------------
python -m src.cli --verbose \\
  --input data/transfers.csv --drivers data/drivers.csv \\
  --vehicles data/vehicles.csv --hospitals data/hospitals.csv

7. 自定义配置文件
----------------
python -m src.cli --config data/custom_config.json \\
  --input data/transfers.csv --drivers data/drivers.csv \\
  --vehicles data/vehicles.csv --hospitals data/hospitals.csv

8. 显示默认配置
--------------
python -m src.cli --show-config
""")


def show_default_config() -> None:
    """显示默认配置"""
    config = {
        "time_limit": 30,
        "metaheuristic": "GREEDY_DESCENT",
        "parallel_search": False,
        "avg_speed_kmh": 40,
        "max_distance_km": 200,
        "parking_wait_time_minutes": 10
    }
    print("默认配置:")
    print("-" * 40)
    for key, value in config.items():
        print(f"  {key}: {value}")
    print("-" * 40)
    print("说明:")
    print("  time_limit: 求解时间限制（秒）")
    print("  metaheuristic: 元启发式算法")
    print("  parallel_search: 是否并行搜索")
    print("  avg_speed_kmh: 平均速度（公里/小时）")
    print("  max_distance_km: 最大行驶距离（公里）")
    print("  parking_wait_time_minutes: 停车等待时间（分钟）")


def version_info() -> None:
    """输出版本信息"""
    print("TransferRoute Solver v0.1.0")
    print("转诊车辆调度优化器")
    print("")
    print("技术栈: Python + OR-Tools + Rich")
    print("功能: 医共体转诊患者车辆接送路径优化")


def output_json(solutions: List, output_path: Path) -> Dict[str, Any]:
    """输出JSON格式结果"""
    try:
        output_file = output_path / "routes.json"
        data = {
            "timestamp": datetime.now().isoformat(),
            "total_routes": len(solutions),
            "routes": [
                {
                    "route": s.route,
                    "total_distance_km": round(s.total_distance, 2),
                    "total_time_minutes": round(s.total_time, 0),
                    "driver_id": s.driver_id,
                    "vehicle_id": s.vehicle_id,
                    "requests": s.requests
                }
                for s in solutions
            ]
        }
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info(f"JSON结果已保存: {output_file}")
        return {"success": True, "message": f"已保存到 {output_file}"}
    except Exception as e:
        return {"success": False, "message": f"JSON输出失败: {str(e)}"}


def output_csv(solutions: List, output_path: Path) -> Dict[str, Any]:
    """输出CSV格式调度表"""
    try:
        output_file = output_path / "routes.csv"
        with open(output_file, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["路线序号", "司机ID", "车辆ID", "路线", "总距离(km)", "总时间(分钟)", "转诊请求IDs"])
            for idx, s in enumerate(solutions, 1):
                writer.writerow([
                    idx,
                    s.driver_id,
                    s.vehicle_id,
                    " -> ".join(s.route) if s.route else "",
                    round(s.total_distance, 2),
                    round(s.total_time, 0),
                    ";".join(s.requests) if s.requests else ""
                ])
        logger.info(f"CSV结果已保存: {output_file}")
        return {"success": True, "message": f"已保存到 {output_file}"}
    except Exception as e:
        return {"success": False, "message": f"CSV输出失败: {str(e)}"}


def output_console(solutions: List, transfers: List, drivers: List,
                  output_path: Path) -> Dict[str, Any]:
    """输出控制台彩色报告（Rich）"""
    try:
        output_file = output_path / "routes_console.txt"

        # 使用 ConsoleReporter 生成报告
        reporter = ConsoleReporter(solutions, transfers, drivers)
        report_content = reporter.generate_full_report()

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report_content)

        logger.info(f"控制台报告已保存: {output_file}")
        return {"success": True, "message": f"已保存到 {output_file}"}
    except Exception as e:
        return {"success": False, "message": f"控制台输出失败: {str(e)}"}


def output_html(solutions: List, transfers: List, drivers: List,
                vehicles: List, output_path: Path) -> Dict[str, Any]:
    """输出HTML可视化报告"""
    try:
        output_file = output_path / "routes_report.html"

        # 使用 HTMLReporter 生成报告
        html_reporter = HTMLReporter(solutions, transfers, drivers)
        html_reporter.save_html(str(output_file))

        logger.info(f"HTML报告已保存: {output_file}")
        return {"success": True, "message": f"已保存到 {output_file}"}
    except Exception as e:
        return {"success": False, "message": f"HTML输出失败: {str(e)}"}


if __name__ == "__main__":
    sys.exit(main())