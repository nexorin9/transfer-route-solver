"""性能基准测试模块"""

import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# 确保导入路径正确
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from src.data_adapter import (
        read_transfer_requests_json,
        read_drivers_csv,
        read_vehicles_csv,
        read_hospitals_csv
    )
    from src.distance_matrix import DistanceMatrixGenerator, load_location_cache
    from src.models import SolverConfig
except ImportError:
    from data_adapter import (
        read_transfer_requests_json,
        read_drivers_csv,
        read_vehicles_csv,
        read_hospitals_csv
    )
    from distance_matrix import DistanceMatrixGenerator, load_location_cache
    from models import SolverConfig


# 数据目录
DATA_DIR = Path(__file__).parent.parent / "data" / "sample"
BENCHMARK_SCENARIOS_FILE = Path(__file__).parent.parent / "data" / "benchmark_scenarios.json"
LOGS_DIR = Path(__file__).parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)


def run_vrp_benchmark(requests, drivers, vehicles, hospitals, location_cache,
                      scenario_name: str, num_requests: int,
                      expected_time: float, time_limit: float,
                      metaheuristic: str = "GREEDY_DESCENT") -> Dict[str, Any]:
    """运行VRP基准测试的通用函数

    参数：
        requests: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        hospitals: 医院列表
        location_cache: 位置经纬度缓存
        scenario_name: 场景名称
        num_requests: 请求数量
        expected_time: 期望时间（秒）
        time_limit: 时间限制（秒）
        metaheuristic: 元启发式算法

    返回：
        基准测试结果字典
    """
    print(f"\n{'=' * 60}")
    print(f"{scenario_name}")
    print(f"{'=' * 60}")
    print(f"请求数: {num_requests}, 车辆数: {len(vehicles)}")

    # 导入VRP求解器（延迟导入，避免启动时就崩溃）
    try:
        from src.vrp_engine import TransferVRPSolver
    except Exception as e:
        return {
            "scenario": scenario_name,
            "name": scenario_name,
            "num_requests": num_requests,
            "num_vehicles": len(vehicles),
            "success": False,
            "message": f"无法导入VRP求解器: {e}",
            "build_time_seconds": 0,
            "solve_time_seconds": 0,
            "total_time_seconds": 0,
            "expected_time_seconds": expected_time,
            "time_limit_seconds": time_limit,
            "meets_expectation": False,
            "objective_value": None,
            "routes_with_stops": 0,
            "total_stops": 0,
            "total_distance": 0.0
        }

    # 构建距离矩阵
    gen = DistanceMatrixGenerator()
    for req in requests:
        gen.add_location_from_address(req.pickup_address, req.pickup_address, location_cache)
        gen.add_location_from_address(req.destination, req.destination, location_cache)
    gen.build()
    distance_matrix = gen.to_distance_matrix_model()

    # 创建求解器
    config = SolverConfig(time_limit=int(time_limit), metaheuristic=metaheuristic)

    try:
        solver = TransferVRPSolver(config)
    except Exception as e:
        return {
            "scenario": scenario_name,
            "name": scenario_name,
            "num_requests": num_requests,
            "num_vehicles": len(vehicles),
            "success": False,
            "message": f"无法创建求解器: {e}",
            "build_time_seconds": 0,
            "solve_time_seconds": 0,
            "total_time_seconds": 0,
            "expected_time_seconds": expected_time,
            "time_limit_seconds": time_limit,
            "meets_expectation": False,
            "error_details": traceback.format_exc()
        }

    # 构建模型
    start_build = time.time()
    try:
        solver.build_model(requests, drivers, vehicles,
                          {h.id: h for h in hospitals}, distance_matrix)
        build_time = time.time() - start_build
    except Exception as e:
        return {
            "scenario": scenario_name,
            "name": scenario_name,
            "num_requests": num_requests,
            "num_vehicles": len(vehicles),
            "success": False,
            "message": f"模型构建失败: {e}",
            "build_time_seconds": time.time() - start_build,
            "solve_time_seconds": 0,
            "total_time_seconds": time.time() - start_build,
            "expected_time_seconds": expected_time,
            "time_limit_seconds": time_limit,
            "meets_expectation": False,
            "error_details": traceback.format_exc()
        }

    # 求解
    start_solve = time.time()
    success = False
    message = "未知错误"
    solutions = []
    stats = {}

    try:
        success, message = solver.solve()
        solve_time = time.time() - start_solve

        if success:
            solutions = solver.parse_solution()
            stats = solver.get_solver_stats()
    except Exception as e:
        solve_time = time.time() - start_solve
        message = f"求解异常: {e}"
        stats = {"error": str(e)}

    total_time = build_time + solve_time

    result = {
        "scenario": scenario_name.replace(" ", "_").lower(),
        "name": scenario_name,
        "num_requests": len(requests),
        "num_vehicles": len(vehicles),
        "success": success,
        "message": message,
        "build_time_seconds": round(build_time, 3),
        "solve_time_seconds": round(solve_time, 3),
        "total_time_seconds": round(total_time, 3),
        "expected_time_seconds": expected_time,
        "time_limit_seconds": time_limit,
        "meets_expectation": success and total_time < expected_time,
        "objective_value": stats.get("objective_value"),
        "routes_with_stops": stats.get("routes_with_stops", 0),
        "total_stops": stats.get("total_stops", 0),
        "total_distance": sum(s.total_distance for s in solutions)
    }

    print(f"求解成功: {result['success']}")
    print(f"消息: {result['message']}")
    print(f"构建时间: {result['build_time_seconds']}s")
    print(f"求解时间: {result['solve_time_seconds']}s")
    print(f"总时间: {result['total_time_seconds']}s")
    print(f"期望时间: <{result['expected_time_seconds']}s")
    print(f"达标: {'✓' if result['meets_expectation'] else '✗'}")
    print(f"路线数: {result['routes_with_stops']}")
    print(f"总停靠点: {result['total_stops']}")
    print(f"总距离: {result['total_distance']:.2f} km")
    print()

    return result


def benchmark_small_scenario() -> Dict[str, Any]:
    """小规模测试场景（10个请求，<1秒目标）

    返回：
        基准测试结果字典
    """
    # 加载数据
    all_transfers = read_transfer_requests_json(str(DATA_DIR / "sample_transfers.json"))
    requests = all_transfers[:10]
    drivers = read_drivers_csv(str(DATA_DIR / "sample_drivers.csv"))[:5]
    vehicles = read_vehicles_csv(str(DATA_DIR / "sample_vehicles.csv"))[:5]
    hospitals = read_hospitals_csv(str(DATA_DIR / "sample_hospitals.csv"))
    location_cache = load_location_cache(str(DATA_DIR / "sample_locations.json"))

    return run_vrp_benchmark(
        requests, drivers, vehicles, hospitals, location_cache,
        "小规模测试场景（10个请求）",
        10, 1, 5
    )


def benchmark_medium_scenario() -> Dict[str, Any]:
    """中等规模测试场景（30个请求，<10秒目标）

    返回：
        基准测试结果字典
    """
    # 加载数据
    all_transfers = read_transfer_requests_json(str(DATA_DIR / "sample_transfers.json"))
    requests = all_transfers[:30]
    drivers = read_drivers_csv(str(DATA_DIR / "sample_drivers.csv"))[:8]
    vehicles = read_vehicles_csv(str(DATA_DIR / "sample_vehicles.csv"))[:8]
    hospitals = read_hospitals_csv(str(DATA_DIR / "sample_hospitals.csv"))
    location_cache = load_location_cache(str(DATA_DIR / "sample_locations.json"))

    return run_vrp_benchmark(
        requests, drivers, vehicles, hospitals, location_cache,
        "中等规模测试场景（30个请求）",
        30, 10, 60
    )


def benchmark_large_scenario() -> Dict[str, Any]:
    """大规模测试场景（50个请求，<60秒目标）

    返回：
        基准测试结果字典
    """
    # 加载数据
    all_transfers = read_transfer_requests_json(str(DATA_DIR / "sample_transfers.json"))
    requests = all_transfers[:50]
    drivers = read_drivers_csv(str(DATA_DIR / "sample_drivers.csv"))[:12]
    vehicles = read_vehicles_csv(str(DATA_DIR / "sample_vehicles.csv"))[:12]
    hospitals = read_hospitals_csv(str(DATA_DIR / "sample_hospitals.csv"))
    location_cache = load_location_cache(str(DATA_DIR / "sample_locations.json"))

    return run_vrp_benchmark(
        requests, drivers, vehicles, hospitals, location_cache,
        "大规模测试场景（50个请求）",
        50, 60, 300
    )


def benchmark_real_data() -> Dict[str, Any]:
    """使用真实规模数据测试

    返回：
        基准测试结果字典
    """
    # 加载全部数据
    all_transfers = read_transfer_requests_json(str(DATA_DIR / "sample_transfers.json"))
    requests = all_transfers
    drivers = read_drivers_csv(str(DATA_DIR / "sample_drivers.csv"))
    vehicles = read_vehicles_csv(str(DATA_DIR / "sample_vehicles.csv"))
    hospitals = read_hospitals_csv(str(DATA_DIR / "sample_hospitals.csv"))
    location_cache = load_location_cache(str(DATA_DIR / "sample_locations.json"))

    return run_vrp_benchmark(
        requests, drivers, vehicles, hospitals, location_cache,
        "真实规模数据测试",
        len(requests), 120, 300,
        metaheuristic="GUIDED_LOCAL_SEARCH"
    )


def compare_metaheuristics() -> Dict[str, Dict[str, Any]]:
    """对比不同求解策略的性能差异

    返回：
        {strategy_name: result_dict}
    """
    print(f"\n{'=' * 60}")
    print("元启发式算法对比测试（30个请求）")
    print(f"{'=' * 60}")

    # 加载数据
    all_transfers = read_transfer_requests_json(str(DATA_DIR / "sample_transfers.json"))
    requests = all_transfers[:30]
    drivers = read_drivers_csv(str(DATA_DIR / "sample_drivers.csv"))[:8]
    vehicles = read_vehicles_csv(str(DATA_DIR / "sample_vehicles.csv"))[:8]
    hospitals = read_hospitals_csv(str(DATA_DIR / "sample_hospitals.csv"))
    location_cache = load_location_cache(str(DATA_DIR / "sample_locations.json"))

    strategies = ["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "TABU_SEARCH"]
    results = {}

    for strategy in strategies:
        print(f"\n策略: {strategy}")
        print("-" * 40)

        result = run_vrp_benchmark(
            requests, drivers, vehicles, hospitals, location_cache,
            f"算法对比-{strategy}",
            30, 10, 60,
            metaheuristic=strategy
        )

        results[strategy] = {
            "strategy": strategy,
            "success": result["success"],
            "message": result["message"],
            "build_time_seconds": result["build_time_seconds"],
            "solve_time_seconds": result["solve_time_seconds"],
            "total_time_seconds": result["total_time_seconds"],
            "objective_value": result.get("objective_value"),
            "total_distance": result.get("total_distance", 0)
        }

    return results


def run_all_benchmarks() -> Dict[str, Any]:
    """运行所有基准测试

    返回：
        完整基准测试报告
    """
    print("\n" + "=" * 60)
    print("转诊车辆调度优化器 - 性能基准测试")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    results = {}

    # 小规模场景
    try:
        results["small_scenario"] = benchmark_small_scenario()
    except Exception as e:
        results["small_scenario"] = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }

    # 中等规模场景
    try:
        results["medium_scenario"] = benchmark_medium_scenario()
    except Exception as e:
        results["medium_scenario"] = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }

    # 大规模场景
    try:
        results["large_scenario"] = benchmark_large_scenario()
    except Exception as e:
        results["large_scenario"] = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }

    # 真实数据场景
    try:
        results["real_data_scenario"] = benchmark_real_data()
    except Exception as e:
        results["real_data_scenario"] = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }

    # 算法对比
    try:
        results["metaheuristic_comparison"] = compare_metaheuristics()
    except Exception as e:
        results["metaheuristic_comparison"] = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }

    # 生成汇总报告
    print("\n" + "=" * 60)
    print("基准测试汇总")
    print("=" * 60)

    summary = {
        "timestamp": datetime.now().isoformat(),
        "scenarios": {}
    }

    for name, result in results.items():
        if "error" in result:
            print(f"{name}: 错误 - {result['error']}")
            summary["scenarios"][name] = {"status": "error", "message": result["error"]}
        else:
            meets = result.get("meets_expectation", result.get("success", False))
            print(f"{name}: {'✓ 达标' if meets else '✗ 未达标'} "
                  f"({result.get('total_time_seconds', 0)}s, "
                  f"{result.get('num_requests', 0)}请求)")
            summary["scenarios"][name] = {
                "status": "pass" if meets else "fail",
                "total_time": result.get("total_time_seconds"),
                "num_requests": result.get("num_requests")
            }

    # 保存报告
    log_file = LOGS_DIR / "benchmark.log"
    with open(log_file, 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("转诊车辆调度优化器 - 性能基准测试报告\n")
        f.write("=" * 60 + "\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for name, result in results.items():
            f.write(f"\n{'=' * 40}\n")
            f.write(f"{name}\n")
            f.write(f"{'=' * 40}\n")
            if "error" in result:
                f.write(f"  错误: {result['error']}\n")
                if "traceback" in result:
                    f.write(f"  详情:\n{result['traceback']}\n")
            else:
                for k, v in result.items():
                    if k != "error" and k != "traceback":
                        f.write(f"  {k}: {v}\n")

        f.write("\n\n汇总:\n")
        for name, s in summary["scenarios"].items():
            f.write(f"  {name}: {s['status']}\n")

    print(f"\n报告已保存至: {log_file}")
    print(f"完成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    return summary


if __name__ == "__main__":
    run_all_benchmarks()