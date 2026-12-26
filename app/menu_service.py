import json

from app.database import get_connection


ALLOWED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def get_menu(restaurant_id, diet="veg", allergens=None):
    diet = diet.lower()

    if diet not in ALLOWED_DIETS:
        raise ValueError("Invalid diet preference")

    blocked_allergens = {
        item.strip().casefold()
        for item in (allergens or [])
    }

    conn = get_connection()

    try:
        restaurant = conn.execute(
            """
            SELECT id, name, city, cuisine, rating,
                   is_open, open_hours, price_band
            FROM restaurants
            WHERE id = ?
            """,
            (restaurant_id,),
        ).fetchone()

        if not restaurant:
            return None

        dishes = conn.execute(
            """
            SELECT id, name, veg_type, jain_friendly,
                   spice_level, allergens, price,
                   prep_minutes, rating
            FROM dishes
            WHERE restaurant_id = ?
            ORDER BY rating DESC
            """,
            (restaurant_id,),
        ).fetchall()

        menu_items = []

        for dish in dishes:
            if diet == "veg" and dish["veg_type"] != "veg":
                continue

            if diet == "eggetarian":
                if dish["veg_type"] not in {"veg", "egg"}:
                    continue

            if diet == "jain":
                if (
                    dish["veg_type"] != "veg"
                    or not dish["jain_friendly"]
                ):
                    continue

            dish_allergens = json.loads(dish["allergens"])

            normalized_allergens = {
                item.strip().casefold()
                for item in dish_allergens
            }

            if blocked_allergens.intersection(normalized_allergens):
                continue

            menu_items.append({
                "id": dish["id"],
                "name": dish["name"],
                "veg_type": dish["veg_type"],
                "jain_friendly": bool(dish["jain_friendly"]),
                "spice_level": dish["spice_level"],
                "allergens": dish_allergens,
                "price": dish["price"],
                "prep_minutes": dish["prep_minutes"],
                "rating": dish["rating"],
            })

        return {
            "restaurant": {
                "id": restaurant["id"],
                "name": restaurant["name"],
                "city": restaurant["city"],
                "cuisine": restaurant["cuisine"],
                "rating": restaurant["rating"],
                "is_open": bool(restaurant["is_open"]),
                "open_hours": restaurant["open_hours"],
                "price_band": restaurant["price_band"],
            },
            "count": len(menu_items),
            "menu": menu_items,
        }

    finally:
        conn.close()