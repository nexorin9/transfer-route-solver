"""TransferRoute Solver - 转诊车辆调度优化器"""

from .models import (
    Patient, Vehicle, Driver, Hospital, TransferRequest,
    RouteSolution, SolverConfig, DistanceMatrix,
    UrgencyLevel, VehicleStatus
)

__version__ = "0.1.0"