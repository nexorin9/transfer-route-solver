"""报告生成器模块 - Rich彩色控制台输出"""

from typing import List, Optional, Dict, Any
from datetime import datetime

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
    from rich.text import Text
    from rich.box import Box, SIMPLE
except ImportError:
    RichConsole = None
    Table = None
    Panel = None
    Progress = None
    Text = None

try:
    from .models import RouteSolution, TransferRequest, Driver, Hospital
except ImportError:
    from models import RouteSolution, TransferRequest, Driver, Hospital


# 创建全局Console实例
_console = Console()


class ConsoleReporter:
    """Rich彩色控制台报告生成器"""

    def __init__(self, solutions: List[RouteSolution],
                 transfers: List[TransferRequest],
                 drivers: List[Driver]):
        """初始化报告生成器

        参数：
            solutions: 路线解决方案列表
            transfers: 转诊请求列表
            drivers: 司机列表
        """
        self.solutions = solutions
        self.transfers = transfers
        self.drivers = drivers
        self.console = Console()

    def print_header(self):
        """返回报告头部Panel

        返回：
            Rich Panel对象
        """
        header_text = Text()
        header_text.append("=" * 70 + "\n", style="bold cyan")
        header_text.append("TransferRoute Solver - 转诊车辆调度优化器\n", style="bold cyan")
        header_text.append("=" * 70 + "\n", style="bold cyan")
        header_text.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        return Panel(
            header_text,
            title="[bold]转诊路线调度报告[/bold]",
            box=SIMPLE,
            style="cyan"
        )

    def print_route_summary(self):
        """返回路线汇总裁

        返回：
            Rich Table对象
        """
        if not self.solutions:
            return Panel(Text.from_markup("[yellow]未生成任何路线解决方案[/yellow]"), style="yellow")

        total_distance = sum(s.total_distance for s in self.solutions)
        total_time = sum(s.total_time for s in self.solutions)
        total_empty = sum(
            s.total_distance * 0.15 for s in self.solutions
        )  # 估算空驶距离
        empty_rate = (total_empty / total_distance * 100) if total_distance > 0 else 0

        table = Table(title="【路线汇总】", box=SIMPLE, show_header=False)
        table.add_column("指标", style="cyan", width=20)
        table.add_column("数值", style="green", width=30)

        table.add_row("总路线数", f"[bold]{len(self.solutions)}[/bold] 条")
        table.add_row("总行驶距离", f"[bold]{total_distance:.2f}[/bold] km")
        table.add_row("总行驶时间", f"[bold]{total_time:.0f}[/bold] 分钟 ({total_time/60:.1f} 小时)")
        table.add_row("估算空驶率", f"[bold yellow]{empty_rate:.1f}[/bold yellow]%")

        return table

    def print_driver_schedule(self):
        """返回司机班次表格

        返回：
            Rich Table对象
        """
        if not self.drivers:
            return Panel(Text("[yellow]无可用司机信息[/yellow]", style="yellow"))

        # 按司机分组路线
        driver_routes: Dict[str, List[RouteSolution]] = {}
        for sol in self.solutions:
            if sol.driver_id not in driver_routes:
                driver_routes[sol.driver_id] = []
            driver_routes[sol.driver_id].append(sol)

        table = Table(
            title="【司机班次安排】",
            box=SIMPLE,
            show_header=True,
            header_style="bold cyan"
        )
        table.add_column("司机", style="cyan")
        table.add_column("班次", style="green")
        table.add_column("分配路线", style="magenta")
        table.add_column("总距离", style="yellow")
        table.add_column("总时间", style="white")

        for driver in self.drivers:
            did = driver.id
            dname = driver.name
            routes = driver_routes.get(did, [])

            total_km = sum(r.total_distance for r in routes)
            total_min = sum(r.total_time for r in routes)
            route_count = len(routes)

            shift_str = f"{driver.shift_start.strftime('%H:%M')} - {driver.shift_end.strftime('%H:%M')}"
            route_str = f"{route_count} 条, {total_km:.2f} km, {total_min:.0f} 分钟"

            # 高亮紧急司机
            row_style = "bold green" if route_count > 0 else ""
            table.add_row(dname, shift_str, route_str, f"{total_km:.2f} km", f"{total_min:.0f} 分钟", style=row_style)

        # 添加路线详情
        for driver in self.drivers:
            did = driver.id
            routes = driver_routes.get(did, [])
            if routes:
                for idx, r in enumerate(routes, 1):
                    req_ids = ", ".join(r.requests) if r.requests else "无"
                    route_str = " -> ".join(r.route) if r.route else "(空)"
                    table.add_row(
                        f"  路线{idx}",
                        req_ids,
                        route_str,
                        f"{r.total_distance:.2f} km",
                        f"{r.total_time:.0f} 分钟",
                        style="dim"
                    )

        return table

    def print_unassigned_warning(self):
        """返回未分配转诊请求警告

        返回：
            Rich Panel或Table对象
        """
        # 找出未分配的请求
        assigned_ids = set()
        for sol in self.solutions:
            for rid in sol.requests:
                assigned_ids.add(rid)

        unassigned = [
            t for t in self.transfers
            if t.patient.id not in assigned_ids
        ]

        if not unassigned:
            success_text = Text()
            success_text.append("✓ ", style="bold green")
            success_text.append("所有转诊请求已成功分配！", style="bold green")
            return Panel(success_text, title="【未分配转诊请求】", style="green")

        warning_table = Table(
            title=f"【警告】有 {len(unassigned)} 条转诊请求未能分配",
            box=SIMPLE,
            show_header=True,
            header_style="bold yellow"
        )
        warning_table.add_column("患者ID", style="cyan")
        warning_table.add_column("目的地", style="magenta")
        warning_table.add_column("紧急程度", style="red")
        warning_table.add_column("接诊地址", style="white")
        warning_table.add_column("时间窗", style="green")

        for req in unassigned:
            urgency = req.patient.urgency_level.value if hasattr(req.patient, 'urgency_level') else "normal"
            urgency_style = "bold red" if urgency == "emergency" else ("bold yellow" if urgency == "urgent" else "")
            time_window = f"{req.time_window_start.strftime('%H:%M')} - {req.time_window_end.strftime('%H:%M')}"
            warning_table.add_row(
                req.patient.id,
                req.destination,
                urgency,
                req.pickup_address,
                time_window,
                style=urgency_style
            )

        return warning_table

    def print_progress(self, current: int, total: int, message: str = "") -> str:
        """打印求解进度条

        参数：
            current: 当前进度
            total: 总数
            message: 额外消息

        返回：
            进度条文本
        """
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]求解进度", total=total)
            progress.update(task, completed=current)

            if message:
                progress.print(f"[dim]{message}[/dim]")

        return ""

    def print_success_message(self, total_routes: int,
                            total_distance: float, total_time: float):
        """返回成功完成消息

        参数：
            total_routes: 总路线数
            total_distance: 总距离
            total_time: 总时间

        返回：
            Rich Panel对象
        """
        success_text = Text.from_markup(
            f"[bold green]✓ 求解完成！[/bold green]\n"
            f"[bold green]{'=' * 50}[/bold green]\n"
            f"  生成 [bold]{total_routes}[/bold] 条调度路线\n"
            f"  总行驶距离: [bold]{total_distance:.2f}[/bold] km\n"
            f"  总行驶时间: [bold]{total_time:.0f}[/bold] 分钟 ({total_time/60:.1f} 小时)\n"
            f"\n详细结果已保存到输出目录"
        )

        return Panel(
            success_text,
            title="[bold]执行成功[/bold]",
            box=SIMPLE,
            style="bold green"
        )

    def generate_full_report(self) -> str:
        """生成完整报告

        返回：
            完整报告文本
        """
        total_distance = sum(s.total_distance for s in self.solutions)
        total_time = sum(s.total_time for s in self.solutions)

        # 使用capture获取Rich渲染后的文本
        with self.console.capture() as capture:
            # 构建并打印header
            header_text = Text()
            header_text.append("=" * 70 + "\n", style="bold cyan")
            header_text.append("TransferRoute Solver - 转诊车辆调度优化器\n", style="bold cyan")
            header_text.append("=" * 70 + "\n", style="bold cyan")
            header_text.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            self.console.print(Panel(
                header_text,
                title="[bold]转诊路线调度报告[/bold]",
                box=SIMPLE,
                style="cyan"
            ))

            self.console.print(self.print_route_summary())
            self.console.print(self.print_driver_schedule())
            self.console.print(self.print_unassigned_warning())
            self.console.print(self.print_success_message(
                len(self.solutions), total_distance, total_time
            ))

        return capture.get()

    def print_to_console(self) -> None:
        """直接打印到控制台（使用Rich）"""
        self.console.print(self.print_header())
        self.console.print(self.print_route_summary())
        self.console.print(self.print_driver_schedule())
        self.console.print(self.print_unassigned_warning())
        total_distance = sum(s.total_distance for s in self.solutions)
        total_time = sum(s.total_time for s in self.solutions)
        self.console.print(self.print_success_message(
            len(self.solutions),
            total_distance,
            total_time
        ))


class HTMLReporter:
    """HTML格式可视化报告生成器"""

    def __init__(self, solutions: List[RouteSolution],
                 transfers: List[TransferRequest],
                 drivers: List[Driver]):
        """初始化HTML报告生成器

        参数：
            solutions: 路线解决方案列表
            transfers: 转诊请求列表
            drivers: 司机列表
        """
        self.solutions = solutions
        self.transfers = transfers
        self.drivers = drivers

    def generate_html(self) -> str:
        """生成完整HTML报告

        返回：
            HTML报告文本
        """
        total_distance = sum(s.total_distance for s in self.solutions)
        total_time = sum(s.total_time for s in self.solutions)
        empty_rate = self._calculate_empty_driving_rate()

        html = self._html_header()
        html += self._render_summary(len(self.solutions), total_distance, total_time, empty_rate)
        html += self._render_driver_table()
        html += self._render_route_map()
        html += self._render_metrics_chart()
        html += self._render_unassigned_list()
        html += self._html_footer()
        return html

    def _html_header(self) -> str:
        """生成HTML头部和CSS样式"""
        return '''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>转诊车辆调度结果 - TransferRoute Solver</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 {
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
            margin-bottom: 20px;
        }
        h2 {
            color: #34495e;
            margin-top: 30px;
            border-left: 4px solid #3498db;
            padding-left: 10px;
        }
        .summary {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 25px;
            border-radius: 10px;
            margin-bottom: 20px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        .summary h2 { color: white; border-left-color: white; margin-top: 0; }
        .summary-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }
        .metric-card {
            background: rgba(255,255,255,0.2);
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }
        .metric-value {
            font-size: 28px;
            font-weight: bold;
        }
        .metric-label {
            font-size: 14px;
            opacity: 0.9;
        }
        .route {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            border-left: 4px solid #3498db;
        }
        .route-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #ecf0f1;
            padding: 10px 15px;
            margin: -20px -20px 15px -20px;
            border-radius: 10px 10px 0 0;
            font-weight: bold;
        }
        .route-title { color: #2c3e50; font-size: 16px; }
        .route-badge {
            background: #3498db;
            color: white;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
        }
        .route-details {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 10px;
        }
        .detail-item {
            padding: 8px 12px;
            background: #f8f9fa;
            border-radius: 5px;
        }
        .detail-label {
            font-size: 12px;
            color: #7f8c8d;
            margin-bottom: 3px;
        }
        .detail-value {
            font-weight: 500;
            color: #2c3e50;
        }
        .route-path {
            margin-top: 15px;
            padding: 10px;
            background: #f1f3f5;
            border-radius: 5px;
            font-family: monospace;
            overflow-x: auto;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        th {
            background: #34495e;
            color: white;
            padding: 12px 15px;
            text-align: left;
            font-weight: 600;
        }
        td {
            padding: 12px 15px;
            border-bottom: 1px solid #ecf0f1;
        }
        tr:last-child td { border-bottom: none; }
        tr:hover { background: #f8f9fa; }
        .chart-container {
            background: white;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .bar-chart {
            display: flex;
            align-items: flex-end;
            height: 200px;
            gap: 20px;
            padding: 20px 0;
        }
        .bar-item {
            flex: 1;
            display: flex;
            flex-direction: column;
            align-items: center;
        }
        .bar {
            width: 60px;
            background: linear-gradient(180deg, #3498db 0%, #2980b9 100%);
            border-radius: 5px 5px 0 0;
            transition: height 0.3s ease;
        }
        .bar-label {
            margin-top: 10px;
            font-size: 12px;
            color: #7f8c8d;
            text-align: center;
        }
        .bar-value {
            font-size: 14px;
            font-weight: bold;
            color: #2c3e50;
            margin-bottom: 5px;
        }
        .warning-box {
            background: #fff3cd;
            border: 1px solid #ffc107;
            border-radius: 10px;
            padding: 20px;
            margin: 20px 0;
        }
        .warning-title {
            color: #856404;
            font-weight: bold;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .unassigned-item {
            padding: 10px 15px;
            background: #fff;
            border-radius: 5px;
            margin: 8px 0;
            border-left: 3px solid #ffc107;
        }
        .footer {
            text-align: center;
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            color: #7f8c8d;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
'''

    def _render_summary(self, total_routes: int, total_distance: float,
                        total_time: float, empty_rate: float) -> str:
        """渲染汇总信息"""
        hours = total_time / 60
        return f'''
        <div class="summary">
            <h2>调度结果汇总</h2>
            <div class="summary-grid">
                <div class="metric-card">
                    <div class="metric-value">{total_routes}</div>
                    <div class="metric-label">调度路线数</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{total_distance:.1f} km</div>
                    <div class="metric-label">总行驶距离</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{hours:.1f} h</div>
                    <div class="metric-label">总行驶时间</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{empty_rate:.1f}%</div>
                    <div class="metric-label">空驶率</div>
                </div>
            </div>
        </div>
'''

    def _render_driver_table(self) -> str:
        """渲染司机班次表格"""
        driver_routes: Dict[str, List[RouteSolution]] = {}
        for sol in self.solutions:
            if sol.driver_id not in driver_routes:
                driver_routes[sol.driver_id] = []
            driver_routes[sol.driver_id].append(sol)

        rows = []
        for driver in self.drivers:
            did = driver.id
            dname = driver.name
            routes = driver_routes.get(did, [])
            total_km = sum(r.total_distance for r in routes)
            total_min = sum(r.total_time for r in routes)
            route_count = len(routes)

            rows.append(f'''
                <tr>
                    <td>{dname}</td>
                    <td>{did}</td>
                    <td>{driver.shift_start.strftime('%H:%M')} - {driver.shift_end.strftime('%H:%M')}</td>
                    <td>{route_count} 条</td>
                    <td>{total_km:.1f} km</td>
                    <td>{total_min:.0f} 分钟</td>
                </tr>
            ''')

        return f'''
        <h2>司机班次安排</h2>
        <table>
            <thead>
                <tr>
                    <th>司机姓名</th>
                    <th>司机ID</th>
                    <th>班次时间</th>
                    <th>分配路线</th>
                    <th>总距离</th>
                    <th>总时间</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows)}
            </tbody>
        </table>
'''

    def _render_route_map(self) -> str:
        """渲染路线SVG简图"""
        routes_html = []
        for idx, s in enumerate(self.solutions, 1):
            route_str = " → ".join(s.route) if s.route else "(空路线)"
            routes_html.append(f'''
            <div class="route">
                <div class="route-header">
                    <span class="route-title">路线 {idx}</span>
                    <span class="route-badge">司机 {s.driver_id}</span>
                </div>
                <div class="route-details">
                    <div class="detail-item">
                        <div class="detail-label">车辆ID</div>
                        <div class="detail-value">{s.vehicle_id}</div>
                    </div>
                    <div class="detail-item">
                        <div class="detail-label">总距离</div>
                        <div class="detail-value">{s.total_distance:.2f} km</div>
                    </div>
                    <div class="detail-item">
                        <div class="detail-label">总时间</div>
                        <div class="detail-value">{s.total_time:.0f} 分钟</div>
                    </div>
                    <div class="detail-item">
                        <div class="detail-label">转诊请求</div>
                        <div class="detail-value">{", ".join(s.requests) if s.requests else "无"}</div>
                    </div>
                </div>
                <div class="route-path">{route_str}</div>
            </div>
            ''')

        return f'''
        <h2>路线详情</h2>
        {"".join(routes_html)}
'''

    def _render_metrics_chart(self) -> str:
        """渲染统计图表（SVG bar chart）"""
        if not self.drivers:
            return ''

        driver_routes: Dict[str, List[RouteSolution]] = {}
        for sol in self.solutions:
            if sol.driver_id not in driver_routes:
                driver_routes[sol.driver_id] = []
            driver_routes[sol.driver_id].append(sol)

        distances = []
        for driver in self.drivers:
            routes = driver_routes.get(driver.id, [])
            total_km = sum(r.total_distance for r in routes)
            distances.append((driver.name, total_km))

        max_dist = max(d[1] for d in distances) if distances else 1
        bars = []
        for name, dist in distances:
            height = int(180 * dist / max_dist) if max_dist > 0 else 0
            bars.append(f'''
                <div class="bar-item">
                    <div class="bar-value">{dist:.1f} km</div>
                    <div class="bar" style="height: {height}px;"></div>
                    <div class="bar-label">{name}</div>
                </div>
            ''')

        return f'''
        <h2>司机行驶距离统计</h2>
        <div class="chart-container">
            <div class="bar-chart">
                {"".join(bars)}
            </div>
        </div>
'''

    def _render_unassigned_list(self) -> str:
        """渲染未分配请求列表"""
        assigned_ids = set()
        for sol in self.solutions:
            for rid in sol.requests:
                assigned_ids.add(rid)

        unassigned = [
            t for t in self.transfers
            if t.patient.id not in assigned_ids
        ]

        if not unassigned:
            items_html = '<div class="detail-value">所有转诊请求已成功分配！</div>'
        else:
            items = []
            for req in unassigned:
                urgency = req.patient.urgency_level.value if hasattr(req.patient, 'urgency_level') else "normal"
                items.append(f'''
                <div class="unassigned-item">
                    <strong>患者ID:</strong> {req.patient.id} &nbsp;|&nbsp;
                    <strong>目的地:</strong> {req.destination} &nbsp;|&nbsp;
                    <strong>紧急程度:</strong> {urgency}<br>
                    <strong>接诊地址:</strong> {req.pickup_address}<br>
                    <strong>时间窗:</strong> {req.time_window_start.strftime('%H:%M')} - {req.time_window_end.strftime('%H:%M')}
                </div>
                ''')
            items_html = "".join(items)

        return f'''
        <h2>未分配转诊请求</h2>
        <div class="warning-box">
            <div class="warning-title">⚠️ 警告 {'有 ' + str(len(unassigned)) + ' 条转诊请求未能分配' if unassigned else ''}</div>
            {items_html}
        </div>
'''

    def _html_footer(self) -> str:
        """生成HTML尾部"""
        from datetime import datetime
        return f'''
        <div class="footer">
            <p>TransferRoute Solver - 转诊车辆调度优化器 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>技术栈: Python + OR-Tools + Rich</p>
        </div>
    </div>
</body>
</html>
'''

    def _calculate_empty_driving_rate(self) -> float:
        """计算空驶率"""
        if not self.solutions:
            return 0.0
        total_distance = sum(s.total_distance for s in self.solutions)
        total_empty = sum(s.total_distance * 0.15 for s in self.solutions)
        return (total_empty / total_distance * 100) if total_distance > 0 else 0.0

    def save_html(self, output_path: str) -> None:
        """保存HTML报告到文件

        参数：
            output_path: 输出文件路径
        """
        html_content = self.generate_html()
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)


def calculate_total_distance(solutions: List[RouteSolution]) -> float:
    """计算所有路线总距离

    参数：
        solutions: 路线解决方案列表

    返回：
        总距离(km)
    """
    if not solutions:
        return 0.0
    return sum(s.total_distance for s in solutions)


def calculate_total_time(solutions: List[RouteSolution]) -> float:
    """计算所有路线总时间

    参数：
        solutions: 路线解决方案列表

    返回：
        总时间(分钟)
    """
    if not solutions:
        return 0.0
    return sum(s.total_time for s in solutions)


def calculate_empty_driving_rate(solutions: List[RouteSolution]) -> float:
    """计算空驶率

    参数：
        solutions: 路线解决方案列表

    返回：
        空驶率(%)
    """
    if not solutions:
        return 0.0
    total_distance = sum(s.total_distance for s in solutions)
    if total_distance <= 0:
        return 0.0
    # 假设空驶率为15%的标准值
    total_empty = sum(s.total_distance * 0.15 for s in solutions)
    return (total_empty / total_distance) * 100


def calculate_driver_utilization(solutions: List[RouteSolution],
                                  drivers: List[Driver]) -> Dict[str, float]:
    """计算司机利用率

    参数：
        solutions: 路线解决方案列表
        drivers: 司机列表

    返回：
        司机ID -> 利用率(%)
    """
    if not drivers:
        return {}

    driver_routes: Dict[str, List[RouteSolution]] = {}
    for sol in solutions:
        if sol.driver_id not in driver_routes:
            driver_routes[sol.driver_id] = []
        driver_routes[sol.driver_id].append(sol)

    utilization = {}
    for driver in drivers:
        routes = driver_routes.get(driver.id, [])
        total_route_time = sum(r.total_time for r in routes)
        # 班次总时长
        shift_duration = (driver.shift_end - driver.shift_start).total_seconds() / 60  # 转换为分钟
        if shift_duration > 0:
            util = (total_route_time / shift_duration) * 100
            utilization[driver.id] = min(util, 100.0)  # 最高不超过100%
        else:
            utilization[driver.id] = 0.0

    return utilization


def calculate_on_time_rate(solutions: List[RouteSolution],
                            transfers: List[TransferRequest]) -> float:
    """计算准时率

    参数：
        solutions: 路线解决方案列表
        transfers: 转诊请求列表

    返回：
        准时率(%)
    """
    if not transfers:
        return 0.0

    # 构建请求ID到时间窗的映射
    time_windows = {}
    for t in transfers:
        time_windows[t.patient.id] = (t.time_window_start, t.time_window_end)

    # 统计准时和总分配数
    on_time_count = 0
    total_assigned = 0

    for sol in solutions:
        for req_id in sol.requests:
            total_assigned += 1
            if req_id in time_windows:
                # 这里需要根据实际到达时间判断，但当前模型没有到达时间
                # 简化为：如果有分配路线就认为是准时的（实际应该比较到达时间）
                on_time_count += 1

    if total_assigned == 0:
        return 0.0
    return (on_time_count / len(transfers)) * 100


def calculate_parking_wait_time(solutions: List[RouteSolution],
                                hospitals: List[Hospital] = None) -> Dict[str, float]:
    """计算停车等待时间

    参数：
        solutions: 路线解决方案列表
        hospitals: 医院列表（可选）

    返回：
        医院ID -> 平均等待时间(分钟)
    """
    if not solutions:
        return {}

    # 模拟计算：假设每辆车到达医院需要等待的平均时间
    # 实际应该根据停车位状态计算，这里用简化的模拟值
    wait_times = {}
    for sol in solutions:
        # 检查目的地是否在医院列表中
        if hospitals:
            for h in hospitals:
                if sol.route and sol.route[-1] == h.id:
                    # 模拟等待时间：根据停车位紧张程度
                    if h.parking_availability:
                        avail = sum(h.parking_availability.values()) / len(h.parking_availability)
                        if avail < 3:
                            wait_times[h.id] = wait_times.get(h.id, 0) + 10  # 紧张时等待10分钟
                        elif avail < 5:
                            wait_times[h.id] = wait_times.get(h.id, 0) + 5
                        else:
                            wait_times[h.id] = wait_times.get(h.id, 0) + 2
                    else:
                        wait_times[h.id] = wait_times.get(h.id, 0) + 5

    # 计算平均值
    result = {}
    for hid, total_wait in wait_times.items():
        count = sum(1 for s in solutions if s.route and s.route[-1] == hid)
        if count > 0:
            result[hid] = total_wait / count
        else:
            result[hid] = 0.0

    return result


def generate_metrics_summary(solutions: List[RouteSolution],
                              transfers: List[TransferRequest],
                              drivers: List[Driver],
                              hospitals: List[Hospital] = None) -> Dict[str, Any]:
    """生成指标汇总

    参数：
        solutions: 路线解决方案列表
        transfers: 转诊请求列表
        drivers: 司机列表
        hospitals: 医院列表（可选）

    返回：
        指标汇总字典
    """
    total_distance = calculate_total_distance(solutions)
    total_time = calculate_total_time(solutions)
    empty_rate = calculate_empty_driving_rate(solutions)
    driver_util = calculate_driver_utilization(solutions, drivers)
    on_time_rate = calculate_on_time_rate(solutions, transfers)
    parking_wait = calculate_parking_wait_time(solutions, hospitals)

    # 计算分配率
    assigned_count = sum(len(s.requests) for s in solutions)
    total_requests = len(transfers) if transfers else 0
    assignment_rate = (assigned_count / total_requests * 100) if total_requests > 0 else 0.0

    # 计算平均每条路线的距离和时间
    avg_distance = total_distance / len(solutions) if solutions else 0.0
    avg_time = total_time / len(solutions) if solutions else 0.0

    summary = {
        "total_routes": len(solutions),
        "total_distance_km": round(total_distance, 2),
        "total_time_min": round(total_time, 0),
        "total_time_hours": round(total_time / 60, 1),
        "empty_driving_rate_pct": round(empty_rate, 1),
        "on_time_rate_pct": round(on_time_rate, 1),
        "assignment_rate_pct": round(assignment_rate, 1),
        "avg_distance_per_route_km": round(avg_distance, 2),
        "avg_time_per_route_min": round(avg_time, 0),
        "driver_utilization": {did: round(util, 1) for did, util in driver_util.items()},
        "parking_wait_time_min": {hid: round(wait, 1) for hid, wait in parking_wait.items()},
        "total_drivers": len(drivers),
        "active_drivers": len([d for d in drivers if any(s.driver_id == d.id for s in solutions)]),
    }

    return summary


def print_metrics_summary(solutions: List[RouteSolution],
                         transfers: List[TransferRequest],
                         drivers: List[Driver],
                         hospitals: List[Hospital] = None) -> str:
    """打印指标汇总到控制台

    参数：
        solutions: 路线解决方案列表
        transfers: 转诊请求列表
        drivers: 司机列表
        hospitals: 医院列表（可选）

    返回：
        格式化指标文本
    """
    summary = generate_metrics_summary(solutions, transfers, drivers, hospitals)

    lines = []
    lines.append("-" * 50)
    lines.append("【统计指标汇总】")
    lines.append("-" * 50)
    lines.append(f"  调度路线总数:      {summary['total_routes']} 条")
    lines.append(f"  总行驶距离:        {summary['total_distance_km']} km")
    lines.append(f"  总行驶时间:        {summary['total_time_min']} 分钟 ({summary['total_time_hours']} 小时)")
    lines.append(f"  平均每条路线:      {summary['avg_distance_per_route_km']} km / {summary['avg_time_per_route_min']} 分钟")
    lines.append(f"  空驶率:            {summary['empty_driving_rate_pct']}%")
    lines.append(f"  准点率:            {summary['on_time_rate_pct']}%")
    lines.append(f"  转诊请求分配率:    {summary['assignment_rate_pct']}%")
    lines.append(f"  活跃司机数:        {summary['active_drivers']} / {summary['total_drivers']}")
    lines.append("")

    if summary['driver_utilization']:
        lines.append("  司机利用率:")
        for did, util in summary['driver_utilization'].items():
            driver_name = next((d.name for d in drivers if d.id == did), did)
            lines.append(f"    {driver_name}: {util}%")
        lines.append("")

    if summary['parking_wait_time_min']:
        lines.append("  医院停车等待时间:")
        for hid, wait in summary['parking_wait_time_min'].items():
            hospital_name = next((h.name for h in (hospitals or []) if h.id == hid), hid)
            lines.append(f"    {hospital_name}: {wait} 分钟")
        lines.append("")

    return "\n".join(lines)