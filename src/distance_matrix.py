"""路网距离矩阵生成模块"""

import json
import math
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

try:
    from .models import TransferRequest, DistanceMatrix
except ImportError:
    from models import TransferRequest, DistanceMatrix


# 地球平均半径（km）
EARTH_RADIUS_KM = 6371.0

# 默认平均速度（km/h）
DEFAULT_AVG_SPEED_KMH = 40.0


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """根据经纬度计算球面距离（ Haversine 公式）

    参数：
        lat1, lon1: 起点经纬度（十进制度数）
        lat2, lon2: 终点经纬度（十进制度数）

    返回：
        球面距离（公里）
    """
    # 转换为弧度
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    lon1_rad = math.radians(lon1)
    lon2_rad = math.radians(lon2)

    # Haversine 公式
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))

    return EARTH_RADIUS_KM * c


def build_distance_matrix(locations: List[Tuple[str, float, float]]) -> List[List[float]]:
    """为所有地点生成距离矩阵

    参数：
        locations: [(location_id, latitude, longitude), ...]

    返回：
        二维距离矩阵 distances[i][j] = 从 i 到 j 的距离（km）
    """
    n = len(locations)
    distances = [[0.0] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            if i == j:
                distances[i][j] = 0.0
            else:
                _, lat1, lon1 = locations[i]
                _, lat2, lon2 = locations[j]
                distances[i][j] = haversine_distance(lat1, lon1, lat2, lon2)

    return distances


def build_time_matrix(distances: List[List[float]], avg_speed: float = DEFAULT_AVG_SPEED_KMH) -> List[List[float]]:
    """根据距离矩阵计算预估时间矩阵

    参数：
        distances: 距离矩阵（km）
        avg_speed: 平均速度（km/h），默认 40km/h

    返回：
        二维时间矩阵 times[i][j] = 从 i 到 j 的预估时间（分钟）
    """
    n = len(distances)
    times = [[0.0] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            if i == j:
                times[i][j] = 0.0
            else:
                # 时间（小时）= 距离（km）/ 速度（km/h）
                time_hours = distances[i][j] / avg_speed
                # 转换为分钟
                times[i][j] = time_hours * 60.0

    return times


class DistanceMatrixGenerator:
    """距离矩阵生成器"""

    def __init__(self, avg_speed: float = DEFAULT_AVG_SPEED_KMH):
        """初始化生成器

        参数：
            avg_speed: 平均速度（km/h），用于计算时间矩阵
        """
        self.avg_speed = avg_speed
        self.locations: List[Tuple[str, float, float]] = []
        self.location_index: Dict[str, int] = {}
        self.distance_matrix: Optional[List[List[float]]] = None
        self.time_matrix: Optional[List[List[float]]] = None

    def add_location(self, location_id: str, latitude: float, longitude: float) -> None:
        """添加一个地点

        参数：
            location_id: 地点ID
            latitude: 纬度
            longitude: 经度
        """
        if location_id in self.location_index:
            raise ValueError(f"地点ID已存在: {location_id}")

        idx = len(self.locations)
        self.locations.append((location_id, latitude, longitude))
        self.location_index[location_id] = idx

    def add_location_from_address(self, location_id: str, address: str,
                                  location_cache: Optional[Dict[str, Tuple[float, float]]] = None) -> bool:
        """从地址添加地点（使用预缓存的经纬度）

        参数：
            location_id: 地点ID
            address: 地址描述
            location_cache: 地址->(纬度, 经度) 的缓存字典

        返回：
            True 如果成功添加，False 如果地址不在缓存中或地点已存在
        """
        # 检查地点是否已存在（避免重复添加导致错误）
        if location_id in self.location_index:
            return True

        if location_cache and address in location_cache:
            lat, lon = location_cache[address]
            self.add_location(location_id, lat, lon)
            return True
        return False

    def build(self) -> None:
        """构建距离和时间矩阵"""
        if len(self.locations) < 2:
            raise ValueError("至少需要2个地点才能构建矩阵")

        self.distance_matrix = build_distance_matrix(self.locations)
        self.time_matrix = build_time_matrix(self.distance_matrix, self.avg_speed)

    def get_distance(self, from_loc: str, to_loc: str) -> float:
        """获取两地之间的距离（km）

        参数：
            from_loc: 起点地点ID
            to_loc: 终点地点ID

        返回：
            距离（km），如果地点不存在返回 -1
        """
        if self.distance_matrix is None:
            raise RuntimeError("矩阵尚未构建，请先调用 build()")

        if from_loc not in self.location_index or to_loc not in self.location_index:
            return -1.0

        i = self.location_index[from_loc]
        j = self.location_index[to_loc]
        return self.distance_matrix[i][j]

    def get_time(self, from_loc: str, to_loc: str) -> float:
        """获取两地之间的预估时间（分钟）

        参数：
            from_loc: 起点地点ID
            to_loc: 终点地点ID

        返回：
            时间（分钟），如果地点不存在返回 -1
        """
        if self.time_matrix is None:
            raise RuntimeError("矩阵尚未构建，请先调用 build()")

        if from_loc not in self.location_index or to_loc not in self.location_index:
            return -1.0

        i = self.location_index[from_loc]
        j = self.location_index[to_loc]
        return self.time_matrix[i][j]

    def get_distance_matrix(self) -> List[List[float]]:
        """获取距离矩阵"""
        if self.distance_matrix is None:
            raise RuntimeError("矩阵尚未构建")
        return self.distance_matrix

    def get_time_matrix(self) -> List[List[float]]:
        """获取时间矩阵"""
        if self.time_matrix is None:
            raise RuntimeError("矩阵尚未构建")
        return self.time_matrix

    def to_distance_matrix_model(self) -> DistanceMatrix:
        """转换为 DistanceMatrix 数据模型"""
        if self.distance_matrix is None or self.time_matrix is None:
            raise RuntimeError("矩阵尚未构建")

        location_ids = [loc[0] for loc in self.locations]
        return DistanceMatrix(
            locations=location_ids,
            distances=self.distance_matrix,
            times=self.time_matrix
        )

    def export_to_json(self, file_path: str) -> None:
        """导出矩阵到 JSON 文件

        参数：
            file_path: 输出文件路径
        """
        if self.distance_matrix is None or self.time_matrix is None:
            raise RuntimeError("矩阵尚未构建")

        location_ids = [loc[0] for loc in self.locations]

        data = {
            "locations": location_ids,
            "distances": self.distance_matrix,
            "times": self.time_matrix,
            "avg_speed_kmh": self.avg_speed
        }

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @classmethod
    def load_from_json(cls, file_path: str) -> 'DistanceMatrixGenerator':
        """从 JSON 文件加载矩阵

        参数：
            file_path: 输入文件路径

        返回：
            DistanceMatrixGenerator 实例
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        generator = cls(avg_speed=data.get('avg_speed_kmh', DEFAULT_AVG_SPEED_KMH))

        for loc_id in data['locations']:
            generator.location_index[loc_id] = len(generator.locations)
            generator.locations.append((loc_id, 0.0, 0.0))  # 经纬度需从其他地方获取

        generator.distance_matrix = data['distances']
        generator.time_matrix = data['times']

        return generator


def load_locations_from_requests(requests: List[TransferRequest],
                                  location_cache: Dict[str, Tuple[float, float]]) -> List[Tuple[str, float, float]]:
    """从转诊请求提取所有地点并匹配经纬度

    参数：
        requests: 转诊请求列表
        location_cache: 地址->(纬度, 经度) 的缓存

    返回：
        [(location_id, latitude, longitude), ...]
    """
    seen_addresses = set()
    locations = []

    for req in requests:
        # 患者接诊地址
        if req.pickup_address not in seen_addresses:
            seen_addresses.add(req.pickup_address)
            if req.pickup_address in location_cache:
                lat, lon = location_cache[req.pickup_address]
                locations.append((req.pickup_address, lat, lon))

        # 目的地医院
        if req.destination not in seen_addresses:
            seen_addresses.add(req.destination)
            if req.destination in location_cache:
                lat, lon = location_cache[req.destination]
                locations.append((req.destination, lat, lon))

    return locations


def load_location_cache(file_path: str) -> Dict[str, Tuple[float, float]]:
    """加载地点经纬度缓存

    参数：
        file_path: JSON 文件路径

    返回：
        {address: (latitude, longitude), ...}
    """
    path = Path(file_path)
    if not path.exists():
        return {}

    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    cache = {}
    for item in data:
        address = item.get('address') or item.get('location')
        lat = item.get('latitude') or item.get('lat')
        lon = item.get('longitude') or item.get('lon')
        if address and lat is not None and lon is not None:
            cache[address] = (float(lat), float(lon))

    return cache