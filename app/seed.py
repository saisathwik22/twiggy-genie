import json
from pathlib import Path

from app.database import get_connection, init_db


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "twiggy_genie_v1"


def load_json(filename):
    path = DATA_DIR / filename

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    init_db()

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    conn = get_connection()

    try:
        for restaurant in restaurants:
            conn.execute(
                """
                INSERT OR REPLACE INTO restaurants (
                    id, name, city, cuisine, description,
                    latitude, longitude, rating, open_hours,
                    is_open, price_band
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    restaurant["id"],
                    restaurant["name"],
                    restaurant["city"],
                    restaurant["cuisine"],
                    restaurant["description"],
                    restaurant["lat"],
                    restaurant["lng"],
                    restaurant["rating"],
                    restaurant["open_hours"],
                    int(restaurant["is_open"]),
                    restaurant["price_band"],
                ),
            )

        for dish in dishes:
            conn.execute(
                """
                INSERT OR REPLACE INTO dishes (
                    id, restaurant_id, name, veg_type,
                    jain_friendly, spice_level, allergens,
                    price, prep_minutes, rating
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dish["id"],
                    dish["restaurant_id"],
                    dish["name"],
                    dish["veg_type"],
                    int(dish["jain_friendly"]),
                    dish["spice_level"],
                    json.dumps(dish["allergens"]),
                    dish["price"],
                    dish["prep_minutes"],
                    dish["rating"],
                ),
            )

        conn.commit()

        restaurant_count = conn.execute(
            "SELECT COUNT(*) FROM restaurants"
        ).fetchone()[0]

        dish_count = conn.execute(
            "SELECT COUNT(*) FROM dishes"
        ).fetchone()[0]

        print("Dataset loaded successfully!")
        print(f"Restaurants: {restaurant_count}")
        print(f"Dishes: {dish_count}")

    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()