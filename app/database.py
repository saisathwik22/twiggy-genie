
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_PATH = Path(
    os.getenv("DB_PATH", str(BASE_DIR / "twiggy.db"))
)


def get_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()

    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE,
            password_hash TEXT,
            token_hash TEXT UNIQUE,
            name TEXT,
            address TEXT,
            latitude REAL,
            longitude REAL,
            diet TEXT NOT NULL,
            allergens TEXT NOT NULL DEFAULT '[]',
            city TEXT NOT NULL,
            budget INTEGER NOT NULL DEFAULT 500,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS restaurants (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            cuisine TEXT,
            description TEXT,
            latitude REAL,
            longitude REAL,
            rating REAL,
            open_hours TEXT,
            is_open INTEGER NOT NULL,
            price_band INTEGER
        );

        CREATE TABLE IF NOT EXISTS dishes (
            id TEXT PRIMARY KEY,
            restaurant_id TEXT NOT NULL,
            name TEXT NOT NULL,
            veg_type TEXT NOT NULL,
            jain_friendly INTEGER NOT NULL,
            spice_level INTEGER,
            allergens TEXT NOT NULL DEFAULT '[]',
            price REAL NOT NULL,
            prep_minutes INTEGER,
            rating REAL,
            FOREIGN KEY (restaurant_id)
                REFERENCES restaurants(id)
        );

        CREATE TABLE IF NOT EXISTS carts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE UNIQUE INDEX IF NOT EXISTS
            one_active_cart_per_user
        ON carts(user_id)
        WHERE status = 'ACTIVE';

        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cart_id INTEGER NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            FOREIGN KEY (cart_id) REFERENCES carts(id),
            FOREIGN KEY (dish_id) REFERENCES dishes(id),
            UNIQUE(cart_id, dish_id)
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'PLACED',
            total REAL NOT NULL,
            delivery_address TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            dish_id TEXT NOT NULL,
            dish_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        );

        CREATE TABLE IF NOT EXISTS confirmations (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            cart_id INTEGER NOT NULL,
            cart_version INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (cart_id) REFERENCES carts(id)
        );

        CREATE TABLE IF NOT EXISTS chat_confirmations (
            user_id INTEGER PRIMARY KEY,
            confirmation_id TEXT NOT NULL,
            requires_extra_confirmation INTEGER NOT NULL DEFAULT 0,
            stage TEXT NOT NULL DEFAULT 'AWAITING_CONFIRMATION'
                CHECK(stage IN (
                    'AWAITING_CONFIRMATION',
                    'AWAITING_EXTRA_CONFIRMATION'
                )),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (confirmation_id) REFERENCES confirmations(id)
        );

        CREATE INDEX IF NOT EXISTS idx_restaurants_city
        ON restaurants(city);

        CREATE INDEX IF NOT EXISTS idx_dishes_restaurant
        ON dishes(restaurant_id);

        CREATE INDEX IF NOT EXISTS idx_orders_user
        ON orders(user_id);

        """)

        order_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(orders)"
            ).fetchall()
        }

        if "status_updated_at" not in order_columns:
            conn.execute(
                """
                ALTER TABLE orders
                ADD COLUMN status_updated_at TEXT
                """
            )

        conn.execute(
            """
            UPDATE orders
            SET status_updated_at = COALESCE(
                status_updated_at,
                created_at,
                CURRENT_TIMESTAMP
            )
            """
        )

        conn.commit()
        print("Twiggy Genie database initialized successfully!")

    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
