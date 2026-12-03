from database import get_connection


def get_fleet_utilization_report(start_date: str, end_date: str) -> dict:
    start_ts = f"{start_date} 00:00:00"
    end_ts = f"{end_date} 23:59:59"

    with get_connection() as conn:
        status_rows = conn.execute("SELECT status, COUNT(*) FROM vehicles GROUP BY status").fetchall()
        status_counts = {status: count for status, count in status_rows}
        total_vehicles = sum(status_counts.values())

        in_trip = status_counts.get("В рейсе", 0)
        utilization_percent = round((in_trip / total_vehicles * 100), 1) if total_vehicles > 0 else 0.0

        vehicle_rows = conn.execute("""SELECT
                v.plate_number,
                v.model,
                v.status,
                COUNT(w.id) AS trips_count
            FROM vehicles v
            LEFT JOIN waybills w
                ON v.id = w.vehicle_id
                AND w.created_at BETWEEN ? AND ?
            GROUP BY v.id
            ORDER BY trips_count DESC""", (start_ts, end_ts)).fetchall()

    vehicles_detail = [
        {
            "plate_number": row[0],
            "model": row[1],
            "current_status": row[2],
            "trips_count": row[3],
        }
        for row in vehicle_rows
    ]

    return {
        "total_vehicles": total_vehicles,
        "status_counts": status_counts,
        "utilization_percent": utilization_percent,
        "vehicles_detail": vehicles_detail,
    }

def get_mileage_report(start_date: str, end_date: str) -> list[dict]:
    start_ts = f"{start_date} 00:00:00"
    end_ts = f"{end_date} 23:59:59"

    with get_connection() as conn:
        rows = conn.execute("""SELECT
                v.plate_number,
                v.model,
                COUNT(w.id) AS trips_count,
                COALESCE(SUM(cr.total_distance), 0.0) AS total_mileage_km
            FROM vehicles v
            LEFT JOIN waybills w
                ON v.id = w.vehicle_id
                AND w.created_at BETWEEN ? AND ?
            LEFT JOIN calculated_routes cr
                ON w.route_id = cr.id
            GROUP BY v.id
            ORDER BY total_mileage_km DESC
            """, (start_ts, end_ts)).fetchall()

    return [
        {
            "plate_number": row[0],
            "model": row[1],
            "trips_count": row[2],
            "total_mileage_km": round(row[3], 2),
        }
        for row in rows
    ]

def get_fuel_costs_report(start_date: str, end_date: str, fuel_price_per_liter: float = 65.0) -> list[dict]:
    start_ts = f"{start_date} 00:00:00"
    end_ts = f"{end_date} 23:59:59"

    with get_connection() as conn:
        rows = conn.execute("""SELECT
                v.plate_number,
                v.model,
                COALESCE(SUM(cr.total_distance), 0.0) AS total_km,
                COALESCE(SUM(w.fuel_consumed), 0.0) AS total_liters
            FROM vehicles v
            LEFT JOIN waybills w
                ON v.id = w.vehicle_id
                AND w.created_at BETWEEN ? AND ?
            LEFT JOIN calculated_routes cr
                ON w.route_id = cr.id
            GROUP BY v.id
            ORDER BY total_liters DESC""", (start_ts, end_ts)).fetchall()

    return [
        {
            "plate_number": row[0],
            "model": row[1],
            "total_km": round(row[2], 2),
            "total_liters": round(row[3], 2),
            "total_cost_rub": round(row[3] * fuel_price_per_liter, 2),
        }
        for row in rows
    ]