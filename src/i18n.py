"""国际化模块 - 中文错误消息和日志"""

from typing import Optional, Dict, Any, List


# ============================================
# 中文错误消息字典
# ============================================

ERROR_MESSAGES: Dict[str, str] = {
    # 求解器错误
    "TIMEOUT": "求解超时，请检查约束条件或增加求解时间",
    "NO_SOLUTION": "未找到可行解，请检查数据质量和约束设置",
    "MODEL_BUILD_ERROR": "模型构建失败，请检查输入数据格式",
    "SOLVER_ERROR": "求解器错误，请查看日志获取详细信息",

    # 数据错误
    "DATA_NOT_FOUND": "数据文件未找到，请检查文件路径",
    "VALIDATION_ERROR": "数据验证失败，请检查数据格式和必填字段",
    "FILE_READ_ERROR": "文件读取失败，请检查文件权限",

    # 约束错误
    "CONSTRAINT_CONFLICT": "约束条件冲突，请调整约束参数",
    "CONSTRAINT_VIOLATION": "约束条件违反，请检查输入数据",

    # 配置错误
    "CONFIGURATION_ERROR": "配置错误，请检查配置文件",
    "INVALID_CONFIG": "无效的配置参数，请检查配置格式",

    # 输出错误
    "OUTPUT_ERROR": "输出失败，请检查输出路径和权限",
    "WRITE_ERROR": "文件写入失败，请检查磁盘空间和权限",

    # 未知错误
    "UNKNOWN": "未知错误，请联系技术支持",
    "UNEXPECTED": "未预期的错误，请查看日志获取详细信息",
}


# ============================================
# 中文警告消息
# ============================================

WARNING_MESSAGES: Dict[str, str] = {
    "EMPTY_DATA": "数据为空，请检查输入文件",
    "MISSING_OPTIONAL_FIELD": "可选字段缺失，使用默认值",
    "LOW_PARKING_AVAILABILITY": "医院停车位紧张，请注意安排",
    "TIGHT_TIME_WINDOW": "时间窗较窄，可能影响调度结果",
    "MANY_URGENT_PATIENTS": "紧急患者较多，请优先处理",
    "DRIVER_OVERWORK": "司机工作时间较长，请注意休息",
    "VEHICLE_OVER_CAPACITY": "车辆接近满载，请注意安全",
    "SUBOPTIMAL_SOLUTION": "求解结果可能非最优，请人工确认",
}


# ============================================
# 信息消息
# ============================================

INFO_MESSAGES: Dict[str, str] = {
    "STARTING_SOLVER": "正在启动求解器...",
    "LOADING_DATA": "正在加载数据...",
    "BUILDING_MODEL": "正在构建VRP模型...",
    "SOLVING": "正在求解优化问题...",
    "SOLUTION_FOUND": "求解完成，找到可行解",
    "OUTPUT_GENERATING": "正在生成输出报告...",
    "PROCESS_COMPLETED": "处理完成",
    "EMERGENCY_MODE_ENABLED": "紧急模式已启用",
}


# ============================================
# 提示消息
# ============================================

SUGGESTION_MESSAGES: Dict[str, str] = {
    "INCREASE_TIME_LIMIT": "建议增加求解时间限制",
    "RELAX_CONSTRAINTS": "建议放宽约束条件",
    "REDUCE_REQUESTS": "建议减少转诊请求数量",
    "CHECK_DATA_QUALITY": "建议检查数据质量",
    "USE_EMERGENCY_MODE": "建议使用紧急模式获取近似解",
    "MANUAL_REVIEW": "建议人工审核调度结果",
    "CONTACT_SUPPORT": "如有问题，请联系技术支持",
}


# ============================================
# 函数实现
# ============================================

def get_error_message(error_type: str, default_message: str = "未知错误") -> str:
    """根据错误类型获取中文描述

    参数：
        error_type: 错误类型（如 "TIMEOUT"、"NO_SOLUTION" 等）
        default_message: 默认消息（当找不到对应错误类型时使用）

    返回：
        中文错误消息
    """
    return ERROR_MESSAGES.get(error_type, default_message)


def get_warning_message(warning_type: str, default_message: str = "警告信息") -> str:
    """根据警告类型获取中文描述

    参数：
        warning_type: 警告类型
        default_message: 默认消息

    返回：
        中文警告消息
    """
    return WARNING_MESSAGES.get(warning_type, default_message)


def get_info_message(info_type: str, default_message: str = "提示信息") -> str:
    """根据信息类型获取中文描述

    参数：
        info_type: 信息类型
        default_message: 默认消息

    返回：
        中文信息消息
    """
    return INFO_MESSAGES.get(info_type, default_message)


def get_suggestion_message(suggestion_type: str) -> str:
    """获取建议消息

    参数：
        suggestion_type: 建议类型

    返回：
        中文建议消息
    """
    return SUGGESTION_MESSAGES.get(suggestion_type, "请检查输入数据")


def format_validation_errors(errors: List[Dict[str, Any]]) -> str:
    """格式化验证错误列表

    参数：
        errors: 验证错误列表，每个错误是一个字典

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
        field = err.get("field", "未知字段")
        value = err.get("value", "无")
        reason = err.get("reason", "未知原因")

        lines.append(f"\n{idx}. 字段: {field}")
        lines.append(f"   值: {value}")
        lines.append(f"   原因: {reason}")

    lines.append("\n" + "=" * 50)
    lines.append("提示：请检查数据格式和必填字段")
    lines.append("=" * 50)

    return "\n".join(lines)


def format_warning(message: str, context: Optional[Dict[str, Any]] = None) -> str:
    """格式化警告消息

    参数：
        message: 警告消息内容
        context: 额外上下文信息（可选）

    返回：
        格式化的警告字符串
    """
    warning_text = f"⚠️  警告: {message}"
    if context:
        context_str = " | ".join([f"{k}: {v}" for k, v in context.items()])
        warning_text += f" | 上下文: {context_str}"
    return warning_text


def format_error(error_type: str, message: str, context: Optional[Dict[str, Any]] = None) -> str:
    """格式化错误消息

    参数：
        error_type: 错误类型
        message: 错误消息
        context: 额外上下文信息（可选）

    返回：
        格式化的错误字符串
    """
    error_text = f"❌  错误 [{error_type}]: {message}"
    if context:
        context_str = " | ".join([f"{k}: {v}" for k, v in context.items()])
        error_text += f" | 上下文: {context_str}"
    return error_text


def log_warning(message: str, context: Optional[Dict[str, Any]] = None) -> str:
    """生成中文警告消息文本

    参数：
        message: 警告消息
        context: 额外上下文信息

    返回：
        格式化的中文警告文本
    """
    return format_warning(message, context)


def log_error(error_type: str, message: str, context: Optional[Dict[str, Any]] = None) -> str:
    """生成中文错误消息文本

    参数：
        error_type: 错误类型
        message: 错误消息
        context: 额外上下文信息

    返回：
        格式化的中文错误文本
    """
    return format_error(error_type, message, context)


def generate_recovery_suggestions(error_type: str, context: Optional[Dict[str, Any]] = None) -> List[str]:
    """根据错误类型生成恢复建议

    参数：
        error_type: 错误类型
        context: 额外上下文信息

    返回：
        建议列表
    """
    suggestions = []

    # 基于错误类型的建议
    error_suggestions = {
        "TIMEOUT": ["增加求解时间限制", "减少转诊请求数量", "放宽约束条件"],
        "NO_SOLUTION": ["检查数据质量", "放宽约束条件", "增加可用资源"],
        "MODEL_BUILD_ERROR": ["检查输入数据格式", "验证数据完整性", "查看详细错误日志"],
        "DATA_NOT_FOUND": ["检查文件路径", "确认文件存在", "检查文件权限"],
        "VALIDATION_ERROR": ["检查数据格式", "确认必填字段", "参考示例数据"],
        "CONSTRAINT_CONFLICT": ["调整约束参数", "检查约束一致性", "简化约束条件"],
        "OUTPUT_ERROR": ["检查输出路径", "确认磁盘空间", "检查文件权限"],
    }

    if error_type in error_suggestions:
        suggestions.extend(error_suggestions[error_type])
    else:
        suggestions.extend(["检查输入数据", "查看日志获取详情", "联系技术支持"])

    # 基于上下文的建议
    if context:
        if context.get("requests_count", 0) > 30:
            suggestions.append("请求数量较多，建议分批处理")
        if context.get("has_urgent"):
            suggestions.append("包含紧急患者，建议优先处理")

    # 去重
    seen = set()
    unique_suggestions = []
    for s in suggestions:
        if s not in seen:
            seen.add(s)
            unique_suggestions.append(s)

    return unique_suggestions


# ============================================
# 导出所有翻译函数
# ============================================

__all__ = [
    "ERROR_MESSAGES",
    "WARNING_MESSAGES",
    "INFO_MESSAGES",
    "SUGGESTION_MESSAGES",
    "get_error_message",
    "get_warning_message",
    "get_info_message",
    "get_suggestion_message",
    "format_validation_errors",
    "format_warning",
    "format_error",
    "log_warning",
    "log_error",
    "generate_recovery_suggestions",
]