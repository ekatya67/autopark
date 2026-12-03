import heapq
from dataclasses import dataclass
from database import get_connection


@dataclass
class RouteResult:
    origin: str
    destination: str
    path: list[str]
    total_distance: float




    @property
    def path_description(self) -> str:
        return " -> ".join(self.path)


def get_all_locations() -> dict[int, str]:
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name FROM locations").fetchall()
    return {loc_id: name for loc_id, name in rows}

def build_graph() -> tuple[dict[int, list[tuple[int, float]]], dict[int, str], dict[str, int]]:
    id_to_name = get_all_locations()
    name_to_id = {name.lower(): loc_id for loc_id, name in id_to_name.items()}
    graph: dict[int, list[tuple[int, float]]] = {loc_id: [] for loc_id in id_to_name}

    with get_connection() as conn:
        roads = conn.execute("SELECT from_loc_id, to_loc_id, distance_km FROM roads").fetchall()

    for from_id, to_id, dist in roads:
        if from_id in graph:
            graph[from_id].append((to_id, dist))

    return graph, id_to_name, name_to_id

def find_shortest_route(origin_name: str, dest_name: str) -> RouteResult | None:
    graph, id_to_name, name_to_id = build_graph()

    start_id = name_to_id.get(origin_name.strip().lower())
    end_id = name_to_id.get(dest_name.strip().lower())

    if start_id is None or end_id is None:
        raise ValueError("Один или оба указанных пункта отсутствуют в базе данных.")

    if start_id == end_id:
        city = id_to_name[start_id]
        return RouteResult(city, city, [city], 0.0)

    distances = {node: float("inf") for node in graph}
    distances[start_id] = 0.0
    previous: dict[int, int | None] = {node: None for node in graph}

    priority_queue: list[tuple[float, int]] = [(0.0, start_id)]

    while priority_queue:
        current_dist, current_node = heapq.heappop(priority_queue)
        if current_node == end_id:
            break

        if current_dist > distances[current_node]:
            continue

        for neighbor, weight in graph[current_node]:
            distance = current_dist + weight
            if distance < distances[neighbor]:
                distances[neighbor] = distance
                previous[neighbor] = current_node
                heapq.heappush(priority_queue, (distance, neighbor))

    if distances[end_id] == float("inf"):
        return None

    path_ids = []
    curr: int | None = end_id
    while curr is not None:
        path_ids.append(curr)
        curr = previous[curr]
    path_ids.reverse()

    path_names = [id_to_name[node_id] for node_id in path_ids]

    return RouteResult(
        origin=id_to_name[start_id],
        destination=id_to_name[end_id],
        path=path_names,
        total_distance=distances[end_id]
    )

def save_route_for_order(order_id: int, route: RouteResult) -> int:
    with get_connection() as conn:
        cursor = conn.execute("""INSERT INTO calculated_routes (order_id, path_description, total_distance)
            VALUES (?, ?, ?)""",(order_id, route.path_description, route.total_distance))
        conn.commit()
        return cursor.lastrowid


if __name__ == "__main__":
    result = find_shortest_route("Санкт-Петербург", "Москва")
    if result:
        print(f"Маршрут: {result.path_description}")
        print(f"Общее расстояние: {result.total_distance} км")
    else:
        print("Маршрут не найден.")