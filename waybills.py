from dataclasses import dataclass
from datetime import datetime
from database import get_connection


@dataclass
class Waybill:
    id: int
    route_id: int
    vehicle_id: int
    fuel_consumed: float
    season_coeff: float
    created_at: str


def get_season_coefficient(date_str: str | None = None) -> float:
    if date_str:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
    else:
        dt = datetime.now()

    if dt.month in (11, 12, 1, 2, 3):
        return 1.15
    return 1.0

def calculate_fuel(
    distance_km: float,
    base_fuel_rate: float,
    cargo_weight: float = 0.0,
    season_coeff: float = 1.0) -> float:
    if distance_km < 0 or base_fuel_rate <= 0:
        raise ValueError("Дистанция и базовая норма расхода должны быть положительными.")

    cargo_addition = cargo_weight * 1.3
    effective_rate = base_fuel_rate + cargo_addition

    total_fuel = (distance_km / 100.0) * effective_rate * season_coeff
    return round(total_fuel, 2)

def create_waybill(
    route_id: int,
    vehicle_id: int,
    distance_km: float,
    base_fuel_rate: float,
    cargo_weight: float,
    delivery_date: str | None = None) -> Waybill:
    season_coeff = get_season_coefficient(delivery_date)
    fuel_needed = calculate_fuel(distance_km, base_fuel_rate, cargo_weight, season_coeff)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        cursor = conn.execute("""INSERT INTO waybills (route_id, vehicle_id, fuel_consumed, season_coeff, created_at)
            VALUES (?, ?, ?, ?, ?)""", (route_id, vehicle_id, fuel_needed, season_coeff, created_at))
        conn.commit()
        waybill_id = cursor.lastrowid

    return Waybill(
        id=waybill_id,
        route_id=route_id,
        vehicle_id=vehicle_id,
        fuel_consumed=fuel_needed,
        season_coeff=season_coeff,
        created_at=created_at
    )


def get_waybill_details(waybill_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("""SELECT
                w.id,
                w.created_at,
                v.model,
                v.plate_number,
                cr.path_description,
                cr.total_distance,
                o.cargo_name,
                o.cargo_weight,
                w.season_coeff,
                w.fuel_consumed
            FROM waybills w
            JOIN vehicles v ON w.vehicle_id = v.id
            JOIN calculated_routes cr ON w.route_id = cr.id
            JOIN orders o ON cr.order_id = o.id
            WHERE w.id = ?""", (waybill_id,)).fetchone()
    if not row:
        return None

    return {
        "waybill_id": row[0],
        "created_at": row[1],
        "vehicle_model": row[2],
        "plate_number": row[3],
        "route": row[4],
        "distance_km": row[5],
        "cargo_name": row[6],
        "cargo_weight": row[7],
        "season_coeff": row[8],
        "fuel_consumed": row[9],
    }


if __name__ == "__main__":
    coeff = get_season_coefficient("2026-12-02")
    fuel = calculate_fuel(distance_km=720, base_fuel_rate=18.0, cargo_weight=4.0, season_coeff=coeff)
    print(f"Сезонный коэффициент: {coeff}")
    print(f"Расчётный расход топлива: {fuel} л")