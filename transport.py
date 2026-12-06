import sqlite3
from dataclasses import dataclass
from functools import wraps
from database import get_connection


STATUS_VAR = ("Свободен", "В рейсе", "На ремонте")


@dataclass
class Transport:
    id: int
    plate_number: str
    model: str
    capacity: float
    base_fuel_rate: float
    status: str

    def get_info(self) -> str:
        return (
            f"ID: {self.id} | "
            f"{self.model} | "
            f"Номер: {self.plate_number} | "
            f"Грузоподъёмность: {self.capacity} т | "
            f"Расход: {self.base_fuel_rate} л/100 км | "
            f"Статус: {self.status}"
        )


def admin_only(func):
    @wraps(func)
    def wrapper(*args, role: str = "dispatcher", **kwargs):
        if role != "admin":
            raise PermissionError(
                "Ошибка доступа. Действие разрешено только администратору.")
        return func(*args, **kwargs)
    return wrapper


@admin_only
def add_transport(plate_number: str, model: str,
                  capacity: float, base_fuel_rate: float) -> bool:
    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO vehicles (plate_number, model, capacity, base_fuel_rate, status)
                   VALUES (?, ?, ?, ?, 'Свободен')""", (plate_number.strip().upper(), model.strip(), capacity, base_fuel_rate))
            conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


@admin_only
def edit_transport(vehicle_id: int, model: str,
                   capacity: float, base_fuel_rate: float) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            """UPDATE vehicles
               SET model = ?, capacity = ?, base_fuel_rate = ?
               WHERE id = ?""", (model.strip(), capacity, base_fuel_rate, vehicle_id))
        conn.commit()
    return cur.rowcount > 0


@admin_only
def delete_transport(vehicle_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
        conn.commit()
    return cur.rowcount > 0


def find_suitable_transport(cargo_weight: float) -> Transport | None:
    if cargo_weight <= 0:
        raise ValueError("Вес груза должен быть больше нуля.")

    with get_connection() as conn:
        row = conn.execute(
            """SELECT id, plate_number, model, capacity, base_fuel_rate, status
               FROM vehicles
               WHERE capacity >= ? AND status = 'Свободен'
               ORDER BY capacity ASC
               LIMIT 1""",
            (cargo_weight,)
        ).fetchone()

    if row is None:
        return None

    return Transport(*row)


def print_suitable_transport(cargo_weight: float) -> None:
    vehicle = find_suitable_transport(cargo_weight)

    if vehicle is None:
        print("Подходящий свободный автомобиль не найден.")
        return

    print("Подходящий автомобиль:")
    print(vehicle.get_info())
