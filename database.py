import sqlite3
import os


data_dir = 'data'
db_path = os.path.join(data_dir, 'logist.db')


def get_connection():
    os.makedirs(data_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_number TEXT UNIQUE NOT NULL,
                model TEXT NOT NULL,
                capacity REAL NOT NULL,
                base_fuel_rate REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Свободен'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS roads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_loc_id INTEGER NOT NULL,
                to_loc_id INTEGER NOT NULL,
                distance_km REAL NOT NULL,
                FOREIGN KEY (from_loc_id) REFERENCES locations(id),
                FOREIGN KEY (to_loc_id) REFERENCES locations(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                origin_id INTEGER NOT NULL,
                dest_id INTEGER NOT NULL,
                cargo_name TEXT NOT NULL,
                cargo_weight REAL NOT NULL,
                delivery_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Новая',
                FOREIGN KEY (origin_id) REFERENCES locations(id),
                FOREIGN KEY (dest_id) REFERENCES locations(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS calculated_routes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER UNIQUE NOT NULL,
                path_description TEXT NOT NULL,
                total_distance REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS waybills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                route_id INTEGER UNIQUE NOT NULL,
                vehicle_id INTEGER NOT NULL,
                fuel_consumed REAL NOT NULL,
                season_coeff REAL NOT NULL DEFAULT 1.0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (route_id) REFERENCES calculated_routes(id),
                FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
            )
        """)

        conn.commit()


if __name__ == '__main__':
    init_db()