"""配置管理模块"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class SolverConfig:
    """求解器配置"""
    time_limit: int = 30  # 最大求解时间（秒）
    max_iterations: int = 1000  # 最大迭代次数
    parallel_search: bool = True  # 是否并行搜索
    metaheuristic: str = "GREEDY_DESCENT"  # 元启发式算法
    log_solver_stats: bool = True  # 是否记录求解统计


@dataclass
class NetworkConfig:
    """路网配置"""
    default_speed_kmh: float = 40.0  # 默认平均速度（km/h）
    walking_speed_kmh: float = 5.0  # 步行速度（km/h）
    distance_unit: str = "km"  # 距离单位
    time_unit: str = "min"  # 时间单位


@dataclass
class OutputConfig:
    """输出配置"""
    default_format: str = "console"  # 默认输出格式
    output_dir: str = "output"  # 输出目录
    html_template: str = "default"  # HTML模板
    show_progress: bool = True  # 是否显示进度条


@dataclass
class SystemConfig:
    """系统配置"""
    log_level: str = "INFO"  # 日志级别
    log_dir: str = "logs"  # 日志目录
    verbose: bool = False  # 详细输出
    locale: str = "zh_CN"  # 语言环境


class Config:
    """配置管理类"""

    DEFAULT_CONFIG = {
        "solver": {
            "time_limit": 30,
            "max_iterations": 1000,
            "parallel_search": True,
            "metaheuristic": "GREEDY_DESCENT",
            "log_solver_stats": True
        },
        "network": {
            "default_speed_kmh": 40.0,
            "walking_speed_kmh": 5.0,
            "distance_unit": "km",
            "time_unit": "min"
        },
        "output": {
            "default_format": "console",
            "output_dir": "output",
            "html_template": "default",
            "show_progress": True
        },
        "system": {
            "log_level": "INFO",
            "log_dir": "logs",
            "verbose": False,
            "locale": "zh_CN"
        }
    }

    def __init__(self, config_dict: Optional[Dict[str, Any]] = None):
        """初始化配置

        参数：
            config_dict: 配置字典（可选），若为 None 则使用默认配置
        """
        if config_dict is None:
            self._config = self.DEFAULT_CONFIG.copy()
        else:
            self._config = self._merge_config(self.DEFAULT_CONFIG, config_dict)

        self._solver_config = SolverConfig(**self._config.get("solver", {}))
        self._network_config = NetworkConfig(**self._config.get("network", {}))
        self._output_config = OutputConfig(**self._config.get("output", {}))
        self._system_config = SystemConfig(**self._config.get("system", {}))

    @property
    def solver(self) -> SolverConfig:
        """获取求解器配置"""
        return self._solver_config

    @property
    def network(self) -> NetworkConfig:
        """获取路网配置"""
        return self._network_config

    @property
    def output(self) -> OutputConfig:
        """获取输出配置"""
        return self._output_config

    @property
    def system(self) -> SystemConfig:
        """获取系统配置"""
        return self._system_config

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值

        参数：
            key: 配置键（支持点号分隔，如 "solver.time_limit"）
            default: 默认值

        返回：
            配置值
        """
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def set(self, key: str, value: Any) -> None:
        """设置配置值

        参数：
            key: 配置键（支持点号分隔，如 "solver.time_limit"）
            value: 配置值
        """
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

        # 重建配置对象
        self._rebuild_configs()

    def _rebuild_configs(self) -> None:
        """重建配置对象以反映最新配置"""
        self._solver_config = SolverConfig(**self._config.get("solver", {}))
        self._network_config = NetworkConfig(**self._config.get("network", {}))
        self._output_config = OutputConfig(**self._config.get("output", {}))
        self._system_config = SystemConfig(**self._config.get("system", {}))

    def _merge_config(self, default: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
        """合并默认配置和用户配置"""
        result = default.copy()
        for key, value in user.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_config(result[key], value)
            else:
                result[key] = value
        return result

    def to_dict(self) -> Dict[str, Any]:
        """将配置转换为字典"""
        return self._config.copy()

    def __repr__(self) -> str:
        return f"Config(solver={self._solver_config}, network={self._network_config}, output={self._output_config}, system={self._system_config})"


def get_default_config() -> Config:
    """获取默认配置

    返回：
        默认配置对象
    """
    return Config()


def load_config(file_path: str) -> Config:
    """从JSON文件加载配置

    参数：
        file_path: 配置文件路径

    返回：
        配置对象

    异常：
        FileNotFoundError: 配置文件不存在
        ValueError: 配置文件格式错误
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {file_path}")

    try:
        with open(path, 'r', encoding='utf-8') as f:
            config_dict = json.load(f)

        # 验证配置
        validate_config(config_dict)

        return Config(config_dict)

    except json.JSONDecodeError as e:
        raise ValueError(f"配置文件格式错误 (JSON解析失败): {e}")


def validate_config(config_dict: Dict[str, Any]) -> None:
    """验证配置字典的合法性

    参数：
        config_dict: 配置字典

    异常：
        ValueError: 配置不合法
    """
    errors = []

    # 验证 solver 配置
    solver = config_dict.get("solver", {})
    if not isinstance(solver, dict):
        errors.append("solver 配置必须是字典")
    else:
        if "time_limit" in solver:
            if not isinstance(solver["time_limit"], (int, float)) or solver["time_limit"] <= 0:
                errors.append("solver.time_limit 须为正数")
        if "max_iterations" in solver:
            if not isinstance(solver["max_iterations"], int) or solver["max_iterations"] <= 0:
                errors.append("solver.max_iterations 须为正整数")
        if "metaheuristic" in solver:
            valid_metaheuristics = ["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "TABU_SEARCH", "SIMULATED_ANNEALING"]
            if solver["metaheuristic"] not in valid_metaheuristics:
                errors.append(f"solver.metaheuristic 须为 {valid_metaheuristics} 之一")

    # 验证 network 配置
    network = config_dict.get("network", {})
    if not isinstance(network, dict):
        errors.append("network 配置必须是字典")
    else:
        if "default_speed_kmh" in network:
            if not isinstance(network["default_speed_kmh"], (int, float)) or network["default_speed_kmh"] <= 0:
                errors.append("network.default_speed_kmh 须为正数")

    # 验证 output 配置
    output = config_dict.get("output", {})
    if not isinstance(output, dict):
        errors.append("output 配置必须是字典")
    else:
        if "default_format" in output:
            valid_formats = ["console", "json", "csv", "html"]
            if output["default_format"] not in valid_formats:
                errors.append(f"output.default_format 须为 {valid_formats} 之一")

    # 验证 system 配置
    system = config_dict.get("system", {})
    if not isinstance(system, dict):
        errors.append("system 配置必须是字典")
    else:
        if "log_level" in system:
            valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR"]
            if system["log_level"] not in valid_levels:
                errors.append(f"system.log_level 须为 {valid_levels} 之一")

    if errors:
        raise ValueError(f"配置验证失败: {'; '.join(errors)}")


def save_config(config: Config, file_path: str) -> None:
    """保存配置到JSON文件

    参数：
        config: 配置对象
        file_path: 输出文件路径
    """
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, 'w', encoding='utf-8') as f:
        json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)


def create_default_config_file(output_path: str) -> None:
    """创建默认配置文件

    参数：
        output_path: 输出文件路径
    """
    config = get_default_config()
    save_config(config, output_path)


def load_config_from_env() -> Config:
    """从环境变量加载配置

    支持的环境变量：
    - TRANSFER_ROUTE_TIME_LIMIT: 求解时间限制（秒）
    - TRANSFER_ROUTE_LOG_LEVEL: 日志级别
    - TRANSFER_ROUTE_VERBOSE: 详细输出（true/false）
    - TRANSFER_ROUTE_OUTPUT_DIR: 输出目录

    返回：
        配置对象
    """
    config_dict = Config.DEFAULT_CONFIG.copy()

    # 从环境变量覆盖配置
    if os.environ.get("TRANSFER_ROUTE_TIME_LIMIT"):
        try:
            config_dict["solver"]["time_limit"] = int(os.environ["TRANSFER_ROUTE_TIME_LIMIT"])
        except ValueError:
            pass

    if os.environ.get("TRANSFER_ROUTE_LOG_LEVEL"):
        config_dict["system"]["log_level"] = os.environ["TRANSFER_ROUTE_LOG_LEVEL"].upper()

    if os.environ.get("TRANSFER_ROUTE_VERBOSE"):
        config_dict["system"]["verbose"] = os.environ["TRANSFER_ROUTE_VERBOSE"].lower() == "true"

    if os.environ.get("TRANSFER_ROUTE_OUTPUT_DIR"):
        config_dict["output"]["output_dir"] = os.environ["TRANSFER_ROUTE_OUTPUT_DIR"]

    return Config(config_dict)