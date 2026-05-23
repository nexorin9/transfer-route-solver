"""异常处理模块 - 转诊车辆调度系统"""

from typing import List, Optional, Dict, Any, Callable
from datetime import datetime
import logging

try:
    from .models import RouteSolution, TransferRequest
except ImportError:
    from models import RouteSolution, TransferRequest


logger = logging.getLogger(__name__)


# ============================================
# 异常类定义
# ============================================

class TransferRouteException(Exception):
    """转诊路线调度异常基类"""

    def __init__(self, message: str = "", cause: Optional[Exception] = None):
        super().__init__(message)
        self.message = message
        self.cause = cause
        self.timestamp = datetime.now()

    def __str__(self) -> str:
        if self.cause:
            return f"{self.message} (原因: {self.cause})"
        return self.message


class DataNotFoundError(TransferRouteException):
    """数据文件未找到异常"""

    def __init__(self, file_path: str, file_type: str = "数据"):
        message = f"{file_type}文件未找到: {file_path}"
        super().__init__(message)
        self.file_path = file_path
        self.file_type = file_type


class ValidationError(TransferRouteException):
    """数据验证异常"""

    def __init__(self, field: str, value: Any, reason: str):
        message = f"字段验证失败 [{field}]: {reason} (当前值: {value})"
        super().__init__(message)
        self.field = field
        self.value = value
        self.reason = reason


class SolverError(TransferRouteException):
    """VRP求解器异常"""

    def __init__(self, message: str, error_code: Optional[str] = None, cause: Optional[Exception] = None):
        super().__init__(message, cause)
        self.error_code = error_code


class SolverTimeoutError(SolverError):
    """求解超时异常"""

    def __init__(self, time_limit: int, cause: Optional[Exception] = None):
        message = f"求解超时: 超过设定时间 {time_limit} 秒"
        super().__init__(message, error_code="TIMEOUT", cause=cause)
        self.time_limit = time_limit


class NoSolutionError(SolverError):
    """无解异常"""

    def __init__(self, reason: str = "未找到可行解", cause: Optional[Exception] = None):
        message = f"求解无解: {reason}"
        super().__init__(message, error_code="NO_SOLUTION", cause=cause)
        self.reason = reason


class ModelBuildError(SolverError):
    """模型构建异常"""

    def __init__(self, reason: str, cause: Optional[Exception] = None):
        message = f"VRP模型构建失败: {reason}"
        super().__init__(message, error_code="MODEL_BUILD_ERROR", cause=cause)


class ConstraintConflictError(TransferRouteException):
    """约束冲突异常"""

    def __init__(self, constraint1: str, constraint2: str, reason: str):
        message = f"约束冲突: {constraint1} 与 {constraint2} 冲突 - {reason}"
        super().__init__(message)
        self.constraint1 = constraint1
        self.constraint2 = constraint2
        self.reason = reason


class ConfigurationError(TransferRouteException):
    """配置异常"""

    def __init__(self, config_key: str, reason: str):
        message = f"配置错误 [{config_key}]: {reason}"
        super().__init__(message)
        self.config_key = config_key
        self.reason = reason


class OutputError(TransferRouteException):
    """输出异常"""

    def __init__(self, output_path: str, reason: str):
        message = f"输出失败: 无法写入 {output_path} - {reason}"
        super().__init__(message)
        self.output_path = output_path
        self.reason = reason


# ============================================
# 异常处理函数
# ============================================

def handle_solver_timeout(
    time_limit: int,
    partial_solution: Optional[List[RouteSolution]] = None,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """处理求解超时

    参数：
        time_limit: 超时时间限制（秒）
        partial_solution: 超时前找到的部分解
        context: 额外上下文信息

    返回：
        处理结果字典
    """
    logger.warning(f"求解超时: 超过设定时间 {time_limit} 秒")

    result = {
        "success": False,
        "error_type": "TIMEOUT",
        "error_message": f"求解超时: 超过设定时间 {time_limit} 秒",
        "time_limit": time_limit,
        "has_partial_solution": partial_solution is not None and len(partial_solution) > 0,
        "partial_routes": len(partial_solution) if partial_solution else 0,
        "recovery_suggestion": "建议：1) 增加求解时间限制 2) 减少转诊请求数量 3) 放宽约束条件",
        "context": context or {}
    }

    if partial_solution:
        result["total_distance"] = sum(s.total_distance for s in partial_solution)
        result["total_time"] = sum(s.total_time for s in partial_solution)

    return result


def handle_no_solution(
    reason: str = "未找到可行解",
    requests_count: int = 0,
    constraints: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """处理无解情况

    参数：
        reason: 无解原因
        requests_count: 转诊请求数量
        constraints: 当前约束条件

    返回：
        处理结果字典
    """
    logger.warning(f"求解无解: {reason}")

    result = {
        "success": False,
        "error_type": "NO_SOLUTION",
        "error_message": f"求解无解: {reason}",
        "reason": reason,
        "requests_count": requests_count,
        "recovery_suggestion": generate_recovery_suggestion(reason, requests_count, constraints),
        "constraints": constraints or {}
    }

    return result


def partial_solution_output(
    solutions: List[RouteSolution],
    transfers: List[TransferRequest],
    reason: str = "部分解输出"
) -> Dict[str, Any]:
    """输出部分解

    当无法找到完整解时，输出已找到的部分解供用户参考

    参数：
        solutions: 部分解路线列表
        transfers: 所有转诊请求列表
        reason: 部分解原因说明

    返回：
        包含部分解信息的字典
    """
    logger.info(f"输出部分解: {len(solutions)} 条路线")

    # 计算已分配和未分配的请求
    assigned_ids = set()
    for sol in solutions:
        for rid in sol.requests:
            assigned_ids.add(rid)

    unassigned = [
        {
            "patient_id": t.patient.id,
            "pickup_address": t.pickup_address,
            "destination": t.destination,
            "urgency": t.patient.urgency_level.value if hasattr(t.patient, 'urgency_level') else "normal"
        }
        for t in transfers
        if t.patient.id not in assigned_ids
    ]

    result = {
        "success": True,
        "is_partial": True,
        "message": f"部分解: 找到 {len(solutions)} 条路线，{len(unassigned)} 条请求未分配",
        "reason": reason,
        "solutions": solutions,
        "total_routes": len(solutions),
        "total_distance": sum(s.total_distance for s in solutions),
        "total_time": sum(s.total_time for s in solutions),
        "assigned_count": len(assigned_ids),
        "unassigned_count": len(unassigned),
        "unassigned_requests": unassigned,
        "completion_rate": f"{len(assigned_ids)}/{len(transfers)}" if transfers else "0/0"
    }

    return result


def emergency_mode(
    requests: List[TransferRequest],
    drivers: List,
    vehicles: List,
    hospitals: Dict,
    distance_matrix,
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """紧急模式 - 简化约束快速求解

    当正常求解失败时，启用紧急模式：
    1. 放宽时间窗约束
    2. 放宽司机班次约束
    3. 忽略停车位约束
    4. 使用贪心策略快速求解

    参数：
        requests: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        hospitals: 医院字典
        distance_matrix: 距离矩阵
        config: 配置字典

    返回：
        紧急模式处理结果
    """
    logger.warning("启用紧急模式: 简化约束快速求解")

    # 创建简化的求解配置
    emergency_config = {
        "time_limit": min(30, (config.get("time_limit", 60) if config else 60)),
        "metaheuristic": "GREEDY_DESCENT",  # 最快速的贪心策略
        "relax_time_windows": True,  # 放宽时间窗
        "relax_shift_constraints": True,  # 放宽班次约束
        "ignore_parking": True,  # 忽略停车位
        "vehicle_capacity_multiplier": 1.5,  # 放宽容量限制
    }

    result = {
        "success": False,
        "mode": "EMERGENCY",
        "message": "紧急模式已启用",
        "config": emergency_config,
        "suggestions": [
            "紧急模式使用简化约束，结果可能非最优",
            "建议检查数据质量和约束设置",
            "可手动调整后重新求解",
            "如需精确解，请减少请求数量或增加求解时间"
        ]
    }

    return result


def graceful_degradation(
    error: Exception,
    fallback: Optional[Callable] = None,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """优雅降级处理

    当发生错误时，尽可能保持系统运行并提供有用的错误信息

    参数：
        error: 发生的异常
        fallback: 备用处理函数（可选）
        context: 额外上下文信息

    返回：
        降级处理结果
    """
    logger.error(f"优雅降级处理: {type(error).__name__}: {error}")

    result = {
        "success": False,
        "error_type": type(error).__name__,
        "error_message": str(error),
        "has_fallback": fallback is not None,
        "context": context or {}
    }

    # 如果有备用处理函数，尝试执行
    if fallback:
        try:
            fallback_result = fallback(error)
            result["fallback_result"] = fallback_result
            result["fallback_success"] = True
        except Exception as fb_error:
            logger.error(f"备用处理也失败: {fb_error}")
            result["fallback_result"] = str(fb_error)
            result["fallback_success"] = False

    return result


def format_validation_errors(errors: List[ValidationError]) -> str:
    """格式化验证错误列表

    参数：
        errors: 验证错误列表

    返回：
        格式化的错误字符串
    """
    if not errors:
        return ""

    lines = []
    lines.append("=" * 50)
    lines.append("【数据验证错误】")
    lines.append("=" * 50)

    for idx, err in enumerate(errors, 1):
        lines.append(f"\n{idx}. 字段: {err.field}")
        lines.append(f"   值: {err.value}")
        lines.append(f"   原因: {err.reason}")

    lines.append("\n" + "=" * 50)

    return "\n".join(lines)


def get_error_message(error_type: str, default_message: str = "未知错误") -> str:
    """根据错误类型获取中文描述

    参数：
        error_type: 错误类型
        default_message: 默认消息

    返回：
        中文错误消息
    """
    error_messages = {
        "TIMEOUT": "求解超时，请检查约束条件或增加求解时间",
        "NO_SOLUTION": "未找到可行解，请检查数据质量和约束设置",
        "MODEL_BUILD_ERROR": "模型构建失败，请检查输入数据格式",
        "DATA_NOT_FOUND": "数据文件未找到，请检查文件路径",
        "VALIDATION_ERROR": "数据验证失败，请检查数据格式和必填字段",
        "CONSTRAINT_CONFLICT": "约束条件冲突，请调整约束参数",
        "CONFIGURATION_ERROR": "配置错误，请检查配置文件",
        "OUTPUT_ERROR": "输出失败，请检查输出路径和权限",
        "UNKNOWN": "未知错误，请联系技术支持"
    }

    return error_messages.get(error_type, default_message)


def log_warning(message: str, context: Optional[Dict[str, Any]] = None) -> None:
    """记录中文警告消息

    参数：
        message: 警告消息
        context: 额外上下文信息
    """
    warning_text = f"⚠️ 警告: {message}"
    if context:
        warning_text += f" | 上下文: {context}"
    logger.warning(warning_text)


def log_error_with_context(error: Exception, context: Dict[str, Any]) -> None:
    """记录带上下文的错误信息

    参数：
        error: 异常对象
        context: 上下文信息字典
    """
    error_text = [
        f"❌ 错误: {type(error).__name__}",
        f"   消息: {str(error)}",
        f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"   上下文:"
    ]

    for key, value in context.items():
        error_text.append(f"     - {key}: {value}")

    if error.__cause__:
        error_text.append(f"   原因: {error.__cause__}")

    logger.error("\n".join(error_text))


# ============================================
# CLI 异常捕获装饰器
# ============================================

def cli_exception_handler(func: Callable) -> Callable:
    """CLI异常处理装饰器

    用于包装CLI命令函数，统一捕获和显示异常

    参数：
        func: 要包装的CLI函数

    返回：
        包装后的函数
    """
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except DataNotFoundError as e:
            logger.error(f"数据文件未找到: {e.file_path}")
            print(f"\n❌ 错误: 数据文件未找到 [{e.file_type}]\n   路径: {e.file_path}\n   建议: 请检查文件路径是否正确")
            return 1
        except ValidationError as e:
            logger.error(f"数据验证失败: {e.message}")
            print(f"\n❌ 错误: 数据验证失败\n   字段: {e.field}\n   原因: {e.reason}\n   值: {e.value}")
            return 1
        except SolverTimeoutError as e:
            logger.error(f"求解超时: {e.time_limit}秒")
            print(f"\n❌ 错误: 求解超时\n   时间限制: {e.time_limit}秒\n   建议: 增加求解时间或减少请求数量")
            return 1
        except NoSolutionError as e:
            logger.error(f"求解无解: {e.reason}")
            print(f"\n❌ 错误: 求解无解\n   原因: {e.reason}\n   建议: 检查约束条件是否过于严格")
            return 1
        except ModelBuildError as e:
            logger.error(f"模型构建失败: {e.message}")
            print(f"\n❌ 错误: 模型构建失败\n   原因: {e.message}\n   建议: 检查输入数据格式")
            return 1
        except ConstraintConflictError as e:
            logger.error(f"约束冲突: {e.constraint1} vs {e.constraint2}")
            print(f"\n❌ 错误: 约束冲突\n   {e.constraint1} 与 {e.constraint2} 冲突\n   原因: {e.reason}")
            return 1
        except ConfigurationError as e:
            logger.error(f"配置错误: {e.config_key}")
            print(f"\n❌ 错误: 配置错误\n   配置项: {e.config_key}\n   原因: {e.reason}")
            return 1
        except OutputError as e:
            logger.error(f"输出失败: {e.output_path}")
            print(f"\n❌ 错误: 输出失败\n   路径: {e.output_path}\n   原因: {e.reason}")
            return 1
        except TransferRouteException as e:
            logger.error(f"转诊调度异常: {e.message}")
            print(f"\n❌ 错误: {e.message}")
            return 1
        except Exception as e:
            logger.error(f"未预期的错误: {type(e).__name__}: {e}")
            print(f"\n❌ 未预期的错误: {type(e).__name__}\n   消息: {str(e)}\n   建议: 查看日志获取详细信息")
            return 1

    return wrapper


# ============================================
# 辅助函数
# ============================================

def generate_recovery_suggestion(
    reason: str,
    requests_count: int,
    constraints: Optional[Dict[str, Any]] = None
) -> List[str]:
    """生成恢复建议

    参数：
        reason: 无解原因
        requests_count: 请求数量
        constraints: 当前约束

    返回：
        建议列表
    """
    suggestions = []

    # 基于原因的建议
    if "时间窗" in reason:
        suggestions.append("放宽患者预约时间窗约束")
        suggestions.append("检查时间窗配置是否重叠或过窄")

    if "容量" in reason or "车辆" in reason:
        suggestions.append("增加可用车辆数量")
        suggestions.append("检查车辆容量是否满足需求")

    if "司机" in reason:
        suggestions.append("增加司机数量或延长班次时间")
        suggestions.append("检查司机最大驾驶时长限制")

    if "停车位" in reason:
        suggestions.append("检查医院停车位容量")
        suggestions.append("考虑分批转运或使用替代停车点")

    # 基于数量的建议
    if requests_count > 30:
        suggestions.append("请求数量较多，建议分批处理")

    # 通用建议
    suggestions.append("检查输入数据格式和完整性")
    suggestions.append("尝试使用紧急模式（--emergency）获取近似解")

    # 去重
    seen = set()
    unique_suggestions = []
    for s in suggestions:
        if s not in seen:
            seen.add(s)
            unique_suggestions.append(s)

    return unique_suggestions


def check_data_quality(transfers: List[TransferRequest], drivers: List,
                       vehicles: List, hospitals: Dict) -> Dict[str, Any]:
    """检查数据质量

    参数：
        transfers: 转诊请求列表
        drivers: 司机列表
        vehicles: 车辆列表
        hospitals: 医院字典

    返回：
        数据质量报告
    """
    issues = []
    warnings = []

    # 检查转诊请求
    if not transfers:
        issues.append("转诊请求列表为空")
    else:
        # 检查是否有重复ID
        patient_ids = [t.patient.id for t in transfers]
        if len(patient_ids) != len(set(patient_ids)):
            warnings.append("存在重复的患者ID")

        # 检查时间窗
        for t in transfers:
            if t.time_window_start >= t.time_window_end:
                issues.append(f"患者 {t.patient.id} 的时间窗配置错误")

    # 检查司机
    if not drivers:
        issues.append("司机列表为空")
    else:
        for d in drivers:
            if d.shift_start >= d.shift_end:
                issues.append(f"司机 {d.id} 的班次时间配置错误")

            # 检查是否有重复车辆分配
            assigned_vehicles = [driver.vehicle_id for driver in drivers]
            if assigned_vehicles.count(d.vehicle_id) > 1:
                warnings.append(f"车辆 {d.vehicle_id} 被分配给多个司机")

    # 检查车辆
    if not vehicles:
        issues.append("车辆列表为空")
    else:
        for v in vehicles:
            if v.capacity <= 0:
                issues.append(f"车辆 {v.id} 的容量配置错误")

    # 检查医院
    if not hospitals:
        issues.append("医院列表为空")

    quality_level = "PASS" if not issues else "FAIL" if issues else "WARNING"

    return {
        "quality_level": quality_level,
        "issues": issues,
        "warnings": warnings,
        "summary": f"转诊请求: {len(transfers)}, 司机: {len(drivers)}, 车辆: {len(vehicles)}, 医院: {len(hospitals)}"
    }