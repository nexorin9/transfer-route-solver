"""统一日志管理模块"""

import logging
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime


class SolverLogger:
    """转诊调度求解器专用日志记录器"""

    def __init__(self, name: str = "transfer_route_solver"):
        self.logger = logging.getLogger(name)
        self._file_handler: Optional[logging.FileHandler] = None
        self._console_handler: Optional[logging.Handler] = None

    def setup_logger(
        self,
        level: str = "INFO",
        log_dir: str = "logs",
        log_to_file: bool = True,
        verbose: bool = False
    ) -> None:
        """配置日志记录器

        参数：
            level: 日志级别（DEBUG/INFO/WARNING/ERROR）
            log_dir: 日志文件目录
            log_to_file: 是否输出到文件
            verbose: 是否开启详细输出
        """
        # 清除现有handlers
        self.logger.handlers.clear()

        # 设置日志级别
        if verbose:
            log_level = logging.DEBUG
        else:
            log_level = getattr(logging, level.upper(), logging.INFO)
        self.logger.setLevel(log_level)

        # 日志格式
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        date_format = "%Y-%m-%d %H:%M:%S"
        formatter = logging.Formatter(log_format, date_format)

        # 控制台Handler
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
        self._console_handler = console_handler

        # 文件Handler（可选）
        if log_to_file:
            log_path = Path(log_dir)
            log_path.mkdir(parents=True, exist_ok=True)

            log_file = log_path / f"solver_{datetime.now().strftime('%Y%m%d')}.log"
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
            self._file_handler = file_handler

    def debug(self, message: str) -> None:
        """记录DEBUG级别日志"""
        self.logger.debug(message)

    def info(self, message: str) -> None:
        """记录INFO级别日志"""
        self.logger.info(message)

    def warning(self, message: str) -> None:
        """记录WARNING级别日志"""
        self.logger.warning(message)

    def error(self, message: str) -> None:
        """记录ERROR级别日志"""
        self.logger.error(message)

    def critical(self, message: str) -> None:
        """记录CRITICAL级别日志"""
        self.logger.critical(message)

    def log_data_loading(
        self,
        file_path: str,
        record_count: int,
        record_type: str = "转诊记录"
    ) -> None:
        """记录数据加载过程

        参数：
            file_path: 数据文件路径
            record_count: 加载的记录数量
            record_type: 记录类型描述
        """
        self.info(f"加载{record_type}: {file_path}")
        self.info(f"  -> 成功加载 {record_count} 条记录")

    def log_solving_progress(
        self,
        phase: str,
        current: int,
        total: int,
        extra_info: Optional[str] = None
    ) -> None:
        """记录求解进度

        参数：
            phase: 求解阶段（如"构建模型"、"搜索解"、"验证解"）
            current: 当前进度
            total: 总进度
            extra_info: 额外信息
        """
        progress_msg = f"求解进度 [{phase}]: {current}/{total}"
        if extra_info:
            progress_msg += f" - {extra_info}"
        self.info(progress_msg)

    def log_solution_summary(
        self,
        total_routes: int,
        total_distance: float,
        total_time: float,
        unassigned_count: int = 0,
        solver_time: Optional[float] = None
    ) -> None:
        """记录求解结果汇总

        参数：
            total_routes: 总路线数
            total_distance: 总距离（公里）
            total_time: 总时间（分钟）
            unassigned_count: 未分配请求数
            solver_time: 求解耗时（秒）
        """
        self.info("=" * 50)
        self.info("求解结果汇总")
        self.info("=" * 50)
        self.info(f"  生成路线: {total_routes} 条")
        self.info(f"  总距离: {total_distance:.2f} km")
        self.info(f"  总时间: {total_time:.0f} 分钟")

        if unassigned_count > 0:
            self.warning(f"  未分配请求: {unassigned_count} 条")

        if solver_time is not None:
            self.info(f"  求解耗时: {solver_time:.2f} 秒")

        self.info("=" * 50)

    def log_error(
        self,
        error_type: str,
        error_message: str,
        context: Optional[Dict[str, Any]] = None,
        stack_trace: Optional[str] = None
    ) -> None:
        """记录错误信息

        参数：
            error_type: 错误类型
            error_message: 错误消息
            context: 错误上下文信息
            stack_trace: 堆栈跟踪信息
        """
        self.error(f"[{error_type}] {error_message}")

        if context:
            for key, value in context.items():
                self.error(f"  {key}: {value}")

        if stack_trace:
            self.debug(f"堆栈跟踪:\n{stack_trace}")

    def log_warning(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        """记录警告信息

        参数：
            message: 警告消息
            context: 额外上下文信息
        """
        self.warning(message)
        if context:
            for key, value in context.items():
                self.warning(f"  {key}: {value}")

    def log_driver_schedule(
        self,
        driver_id: str,
        route_count: int,
        total_distance: float,
        shift_start: str,
        shift_end: str
    ) -> None:
        """记录司机班次详情

        参数：
            driver_id: 司机ID
            route_count: 路线数量
            total_distance: 总行驶距离
            shift_start: 班次开始时间
            shift_end: 班次结束时间
        """
        self.info(f"司机 {driver_id} 班次安排:")
        self.info(f"  班次时间: {shift_start} ~ {shift_end}")
        self.info(f"  路线数: {route_count}, 总距离: {total_distance:.2f} km")

    def log_unassigned_requests(
        self,
        requests: List[Dict[str, Any]],
        reason: str = "无法满足约束"
    ) -> None:
        """记录未分配的转诊请求

        参数：
            requests: 未分配请求列表
            reason: 未分配原因
        """
        self.warning(f"未分配请求 ({len(requests)} 条): 原因={reason}")
        for req in requests[:5]:  # 最多显示5条
            self.warning(f"  - {req.get('id', 'unknown')}: {req.get('reason', reason)}")
        if len(requests) > 5:
            self.warning(f"  ... 还有 {len(requests) - 5} 条")


# 全局日志器实例
_global_logger: Optional[SolverLogger] = None


def get_logger(name: str = "transfer_route_solver") -> SolverLogger:
    """获取全局日志器实例

    参数：
        name: 日志记录器名称

    返回：
        SolverLogger实例
    """
    global _global_logger
    if _global_logger is None:
        _global_logger = SolverLogger(name)
    return _global_logger


def setup_logger(
    level: str = "INFO",
    log_dir: str = "logs",
    log_to_file: bool = True,
    verbose: bool = False
) -> SolverLogger:
    """设置并返回全局日志器

    参数：
        level: 日志级别
        log_dir: 日志目录
        log_to_file: 是否输出到文件
        verbose: 详细输出

    返回：
        SolverLogger实例
    """
    global _global_logger
    _global_logger = SolverLogger()
    _global_logger.setup_logger(level, log_dir, log_to_file, verbose)
    return _global_logger


def log_data_loading(file_path: str, record_count: int, record_type: str = "转诊记录") -> None:
    """快捷函数：记录数据加载"""
    logger = get_logger()
    logger.log_data_loading(file_path, record_count, record_type)


def log_solving_progress(phase: str, current: int, total: int, extra_info: Optional[str] = None) -> None:
    """快捷函数：记录求解进度"""
    logger = get_logger()
    logger.log_solving_progress(phase, current, total, extra_info)


def log_solution_summary(
    total_routes: int,
    total_distance: float,
    total_time: float,
    unassigned_count: int = 0,
    solver_time: Optional[float] = None
) -> None:
    """快捷函数：记录求解结果汇总"""
    logger = get_logger()
    logger.log_solution_summary(total_routes, total_distance, total_time, unassigned_count, solver_time)


def log_error(
    error_type: str,
    error_message: str,
    context: Optional[Dict[str, Any]] = None,
    stack_trace: Optional[str] = None
) -> None:
    """快捷函数：记录错误信息"""
    logger = get_logger()
    logger.log_error(error_type, error_message, context, stack_trace)


def log_warning(message: str, context: Optional[Dict[str, Any]] = None) -> None:
    """快捷函数：记录警告信息"""
    logger = get_logger()
    logger.log_warning(message, context)


def configure_logger_from_args(args) -> Optional[SolverLogger]:
    """从CLI参数配置日志器

    参数：
        args: argparse.Namespace对象，包含 verbose 和 output 参数

    返回：
        配置好的SolverLogger实例
    """
    global _global_logger

    log_level = "INFO"
    log_dir = "logs"
    log_to_file = True
    verbose = getattr(args, 'verbose', False)

    _global_logger = SolverLogger()
    _global_logger.setup_logger(
        level=log_level,
        log_dir=log_dir,
        log_to_file=log_to_file,
        verbose=verbose
    )

    return _global_logger


if __name__ == "__main__":
    # 测试日志模块
    logger = setup_logger(level="DEBUG", verbose=True)
    logger.info("测试日志信息")
    logger.log_data_loading("data/transfers.csv", 20, "转诊记录")
    logger.log_solution_summary(5, 125.5, 380, unassigned_count=2, solver_time=3.45)
    logger.log_error("DataNotFoundError", "转诊记录文件不存在", {"file": "transfers.csv"})