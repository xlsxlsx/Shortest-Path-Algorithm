class Vertex:
    def __init__(self, x, y, boundary_idx, vertex_idx):
        self.x = x
        self.y = y
        self.boundary_idx = boundary_idx
        self.vertex_idx = vertex_idx
        self.label = (boundary_idx, vertex_idx)
    # 添加比较运算符
    def __lt__(self, other):
        """定义顶点比较规则用于堆排序"""
        return (self.boundary_idx, self.vertex_idx) < (other.boundary_idx, other.vertex_idx)
class PolygonDomain:
    def __init__(self, outer, holes):
# 外边界按逆时针存储
        self.outer = [Vertex(x, y, 0, i) for i, (x, y) in enumerate(outer)]
# 洞按顺时针存储
        self.holes = [
[Vertex(x, y, hid+1, i) for i, (x, y) in enumerate(hole)]
for hid, hole in enumerate(holes)
]
        self.vertices = self.outer + [v for hole in self.holes for v in
                                      hole]
        self._build_adjacency()

    def get_vertex(self, boundary_idx, vertex_idx):
        if boundary_idx == 0:
            return self.outer[vertex_idx]
        else:
            return self.holes[boundary_idx - 1][vertex_idx]

    def _build_adjacency(self):
        """建立顶点邻接关系（双向邻接）"""
        self.adjacent = {v.label: [] for v in self.vertices}

        # 处理外边界（逆时针）
        for i in range(len(self.outer)):
            curr = self.outer[i]
            prev = self.outer[i - 1]
            next_v = self.outer[(i + 1) % len(self.outer)]
            self.adjacent[curr.label].extend([prev.label,
                                              next_v.label])

            # 处理洞边界（顺时针）
        for hid, hole in enumerate(self.holes, 1):
            for i in range(len(hole)):
                curr = hole[i]
                prev = hole[(i + 1) % len(hole)]  # 顺时针前驱
                next_v = hole[i - 1]  # 顺时针后继
                self.adjacent[curr.label].extend([prev.label,
                                                  next_v.label])

    def are_adjacent(self, a, b):
        """精确判断相邻性"""
        return b.label in self.adjacent.get(a.label, [])

'''-------------------------------------------------------------------------'''


def is_visible(p, q, polygon):
    if polygon.are_adjacent(p, q):
        return True
    from shapely.geometry import LineString, Polygon

    # 构建多边形几何体
    coords = [(v.x, v.y) for v in polygon.outer]
    holes_coords = [
        [(v.x, v.y) for v in hole]
        for hole in polygon.holes
    ]
    poly = Polygon(coords, holes_coords)

    # 创建线段并检查是否完全在内部
    line = LineString([(p.x, p.y), (q.x, q.y)])
    return poly.contains(line)
'''-----------------------------------------------------------'''


def build_visibility_graph(polygon):
    visibility_graph = {v: [] for v in polygon.vertices}
    n = len(polygon.vertices)

    for i in range(n):
        p = polygon.vertices[i]
        for j in range(i + 1, n):
            q = polygon.vertices[j]
            if is_visible(p, q, polygon):
                distance = ((p.x - q.x) ** 2 + (p.y - q.y) ** 2) ** 0.5
                visibility_graph[p].append((q, distance))
                visibility_graph[q].append((p, distance))
    return visibility_graph

'''-----------------------------------------------------------------'''

import heapq


def dijkstra(graph, start):
    distances = {v: float('inf') for v in graph}
    distances[start] = 0
    predecessors = {v: None for v in graph}

    # 使用(距离, 顶点)元组，依赖顶点自身的__lt__实现
    heap = []
    heapq.heappush(heap, (0, start))

    while heap:
        current_dist, u = heapq.heappop(heap)
        if current_dist > distances[u]:
            continue

        for v, weight in graph[u]:
            if distances[v] > current_dist + weight:
                distances[v] = current_dist + weight
                predecessors[v] = u
                heapq.heappush(heap, (distances[v], v))

    return predecessors, distances
'''-------------------------------------------------------------------'''

import math


def calculate_t(epsilon):
    return math.ceil(math.pi / math.asin(1 / (2 * (1 + 1 / epsilon))))


def compute_cones(vertex, t):
    cones = []
    angle_step = 2 * math.pi / t
    base_angle = math.atan2(vertex.y, vertex.x)  # 简化示例，实际需根据邻边计算
    for i in range(t):
        start = base_angle + i * angle_step
        end = start + angle_step
        cones.append((start, end))
    return cones


def build_routing_table(polygon, visibility_graph, epsilon):
    routing_tables = {}
    t = calculate_t(epsilon)

    for v in polygon.vertices:
        # 计算最短路径树
        predecessors, distances = dijkstra(visibility_graph, v)

        # 划分锥形
        cones = compute_cones(v, t)
        cone_map = {i: [] for i in range(t)}

        # 分配可见顶点到锥形
        for neighbor, _ in visibility_graph[v]:
            dx = neighbor.x - v.x
            dy = neighbor.y - v.y
            angle = math.atan2(dy, dx) % (2 * math.pi)
            for i, (start, end) in enumerate(cones):
                if start <= angle < end:
                    cone_map[i].append(neighbor)
                    break

        # 构建路由表条目
        routing_table = []
        for cone_idx in range(t):
            neighbors = cone_map[cone_idx]
            if not neighbors:
                continue

            # 找到最近邻
            closest = min(neighbors, key=lambda n: distances[n])

            # 按边界分组
            boundary_map = {}
            for n in neighbors:
                key = n.boundary_idx
                if key not in boundary_map:
                    boundary_map[key] = []
                boundary_map[key].append(n.vertex_idx)

            # 记录区间
            for b_idx, indices in boundary_map.items():
                indices_sorted = sorted(indices)
                n_vertices = len(polygon.outer) if b_idx == 0 else len(polygon.holes[b_idx - 1])

                # 处理循环区间
                if indices_sorted[-1] - indices_sorted[0] == len(indices_sorted) - 1:
                    k1 = indices_sorted[0]
                    k2 = indices_sorted[-1]
                else:
                    # 区间跨越了循环终点
                    k1 = indices_sorted[0]
                    k2 = indices_sorted[-1] - n_vertices

        routing_tables[v.label] = routing_table
    return routing_tables


def route_packet(start_vertex, target_label, routing_tables, polygon, visibility_graph):
    path = [start_vertex]
    current = start_vertex
    visited = set()

    while current.label != target_label:
        if current in visited:
            raise Exception(f"检测到路由循环在顶点 {current.label}")
        visited.add(current)

        target_b, target_k = target_label
        found = False

        # 优先使用论文路由策略
        for entry in routing_tables.get(current.label, []):
            b_idx, k1, k2, next_label = entry
            if b_idx == target_b and k1 <= target_k <= k2:
                next_vertex = polygon.get_vertex(*next_label)
                path.append(next_vertex)
                current = next_vertex
                found = True
                break

        # 备用策略：使用Dijkstra的最短路径
        if not found:
            predecessors, _ = dijkstra(visibility_graph, current)
            target_vertex = polygon.get_vertex(*target_label)
            if target_vertex not in predecessors:
                raise Exception(f"不可达目标 {target_label}")

            # 回溯最短路径
            shortest_path = []
            walk = target_vertex
            while walk != current:
                shortest_path.append(walk)
                walk = predecessors[walk]
                if walk is None:
                    break
            if walk != current:
                raise Exception(f"无法找到备用路径到 {target_label}")

            # 按顺序添加路径
            for v in reversed(shortest_path):
                path.append(v)
                current = v
            found = True

        if not found:
            raise Exception(f"路由失败在 {current.label}，目标: {target_label}")

    return path


import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon


def plot_polygon(polygon):
    fig, ax = plt.subplots()

    # 绘制外边界（蓝色边线）
    outer_coords = [(v.x, v.y) for v in polygon.outer]
    ax.add_patch(MplPolygon(
        outer_coords,
        fill=False,
        edgecolor='blue',
        linewidth=1
    ))

    # 绘制洞（白色填充+黑色边线）
    for hole in polygon.holes:
        hole_coords = [(v.x, v.y) for v in hole]
        ax.add_patch(MplPolygon(
            hole_coords,
            fill=True,
            edgecolor='black',  # 显式设置边线颜色
            linewidth=1  # 设置边线宽度
        ))

    # 绘制所有顶点
    all_vertices = polygon.outer + [v for hole in polygon.holes for v in hole]
    xs = [v.x for v in all_vertices]
    ys = [v.y for v in all_vertices]
    ax.scatter(xs, ys, color='black', s=20, zorder=2)

    # 设置坐标轴比例
    ax.set_aspect('equal')
    return fig, ax


def plot_path(ax, path, color='red'):
    xs = [v.x for v in path]
    ys = [v.y for v in path]
    ax.plot(xs, ys, color=color, marker='o', linestyle='-', linewidth=2)

# 定义复杂多边形（外边界 + 2个洞）
outer = [(0,0), (10,0), (10,10), (0,10)]
hole1 = [(2,2), (4,2), (4,4), (2,4)]
hole2 = [(6,6), (8,6), (8,8), (6,8)]

polygon = PolygonDomain(outer, [hole1, hole2])

# 构建可见性图（实际使用时需要优化）
visibility_graph = build_visibility_graph(polygon)

# 计算路由表（epsilon=0.5）
routing_tables = build_routing_table(polygon, visibility_graph, epsilon=0.5)

# 选择起点和终点
start = polygon.get_vertex(2, 2)   # 外边界第一个顶点
target = polygon.get_vertex(1, 3)  # 外边界第三个顶点

# 执行路由
# 执行路由时需要传入visibility_graph
path = route_packet(start, target.label, routing_tables, polygon,visibility_graph)

# 可视化
fig, ax = plot_polygon(polygon)
plot_path(ax, path)
plt.show()
