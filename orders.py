from dataclasses import dataclass
from datetime import datetime
from database import get_connection
from transport import find_suitable_transport, Transport
from routing import find_shortest_route, RouteResult
from waybills import get_season_coefficient, calculate_fuel


@dataclass
class OrderSummary:
    order_id: int
    vehicle: Transport
    route: RouteResult
    waybill_id: int
    fuel_consumed: float
    season_coeff: float


def create_and_process_order(
        origin_name: str,
        dest_name: str,
        cargo_name: str,
        cargo_weight: float,
        delivery_date: str) -> OrderSummary:

    if cargo_weight <= 0:
        raise ValueError("Масса груза должна быть больше нуля.")

    route = find_shortest_route(origin_name, dest_name)
    if route is None:
        raise ValueError(
            f"Маршрут между '{origin_name}' и '{dest_name}' не найден в дорожной сети.")

    transport = find_suitable_transport(cargo_weight)
    if transport is None:
        raise ValueError(
            f"Нет свободных машин грузоподъёмностью от {cargo_weight} т.")

    season_coeff = get_season_coefficient(delivery_date)
    fuel_needed = calculate_fuel(
        distance_km=route.total_distance,
        base_fuel_rate=transport.base_fuel_rate,
        cargo_weight=cargo_weight,
        season_coeff=season_coeff)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        orig_row = conn.execute(
            "SELECT id FROM locations WHERE LOWER(name) = ?", (route.origin,)).fetchone()
        dest_row = conn.execute(
            "SELECT id FROM locations WHERE LOWER(name) = ?",
            (route.destination,
             )).fetchone()

        cur_order = conn.execute("""INSERT INTO orders (origin_id, dest_id, cargo_name, cargo_weight, delivery_date, status)
            VALUES (?, ?, ?, ?, ?, 'В работе')""", (orig_row[0], dest_row[0], cargo_name.strip(), cargo_weight, delivery_date))
        order_id = cur_order.lastrowid

        cur_route = conn.execute("""INSERT INTO calculated_routes (order_id, path_description, total_distance)
            VALUES (?, ?, ?)""", (order_id, route.path_description, route.total_distance))
        route_id = cur_route.lastrowid

        cur_waybill = conn.execute("""INSERT INTO waybills (route_id, vehicle_id, fuel_consumed, season_coeff, created_at)
            VALUES (?, ?, ?, ?, ?)""", (route_id, transport.id, fuel_needed, season_coeff, created_at))
        waybill_id = cur_waybill.lastrowid

        conn.execute(
            "UPDATE vehicles SET status = 'В рейсе' WHERE id = ?", (transport.id,))
        conn.commit()

    return OrderSummary(
        order_id=order_id,
        vehicle=transport,
        route=route,
        waybill_id=waybill_id,
        fuel_consumed=fuel_needed,
        season_coeff=season_coeff)


def complete_order(order_id: int) -> bool:
    with get_connection() as conn:
        row = conn.execute("""SELECT w.vehicle_id
            FROM waybills w
            JOIN calculated_routes cr ON w.route_id = cr.id
            WHERE cr.order_id = ?
            """, (order_id,)).fetchone()

        if not row:
            return False

        vehicle_id = row[0]
        conn.execute(
            "UPDATE orders SET status = 'Выполнена' WHERE id = ?", (order_id,))
        conn.execute(
            "UPDATE vehicles SET status = 'Свободен' WHERE id = ?", (vehicle_id,))
        conn.commit()
        return True


def get_all_orders() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("""SELECT
                o.id,
                l1.name AS origin,
                l2.name AS dest,
                o.cargo_name,
                o.cargo_weight,
                o.delivery_date,
                o.status,
                v.plate_number,
                cr.total_distance,
                w.fuel_consumed
            FROM orders o
            JOIN locations l1 ON o.origin_id = l1.id
            JOIN locations l2 ON o.dest_id = l2.id
            LEFT JOIN calculated_routes cr ON cr.order_id = o.id
            LEFT JOIN waybills w ON w.route_id = cr.id
            LEFT JOIN vehicles v ON w.vehicle_id = v.id
            ORDER BY o.id DESC""").fetchall()

    return [
        {
            "id": r[0],
            "origin": r[1],
            "dest": r[2],
            "cargo_name": r[3],
            "cargo_weight": r[4],
            "delivery_date": r[5],
            "status": r[6],
            "plate_number": r[7] or "—",
            "distance_km": r[8] or 0.0,
            "fuel_consumed": r[9] or 0.0,
        }
        for r in rows
    ]


if __name__ == "__main__":
    summary = create_and_process_order(
        origin_name="Санкт-Петербург",
        dest_name="Москва",
        cargo_name="Стройматериалы",
        cargo_weight=4.5,
        delivery_date="2026-12-05"
    )
    print(f"Заявка №{summary.order_id} оформлена!")
    print(f"Машина: {summary.vehicle.model} ({summary.vehicle.plate_number})")
    print(
        f"Маршрут: {
            summary.route.path_description} ({
            summary.route.total_distance} км)")
    print(
        f"Путевой лист №{
            summary.waybill_id}, расход топлива: {
            summary.fuel_consumed} л")
