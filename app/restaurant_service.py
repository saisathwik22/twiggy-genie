import json

from app.database import get_connection


def search_restaurants(
    city=None,
    cuisine=None,
    diet="veg",
    allergens=None,
    max_price=None,
    min_rating=None,
):
    allergens = {
        item.strip().casefold()
        for item in (allergens or [])
    }

    if diet not in {"veg", "jain", "eggetarian", "nonveg"}:
        raise ValueError("Invalid diet")

    conn = get_connection()

    try:
        query = "SELECT * FROM restaurants WHERE 1=1"
        params = []

        if city:
            query += " AND LOWER(city) = LOWER(?)"
            params.append(city)

        if cuisine:
            query += " AND LOWER(cuisine) LIKE LOWER(?)"
            params.append(f"%{cuisine}%")

        if min_rating is not None:
            query += " AND rating >= ?"
            params.append(min_rating)

        query += " ORDER BY rating DESC"

        restaurants = conn.execute(query, params).fetchall()

        results = []

        for restaurant in restaurants:
            dish_query = """
                SELECT * FROM dishes
                WHERE restaurant_id = ?
            """
            dish_params = [restaurant["id"]]

            if diet == "veg":
                dish_query += " AND veg_type = 'veg'"
            elif diet == "jain":
                dish_query += """
                    AND veg_type = 'veg'
                    AND jain_friendly = 1
                """
            elif diet == "eggetarian":
                dish_query += " AND veg_type IN ('veg', 'egg')"

            if max_price is not None:
                dish_query += " AND price <= ?"
                dish_params.append(max_price)

            dishes = conn.execute(
                dish_query, dish_params
            ).fetchall()

            safe_dishes = []

            for dish in dishes:
                dish_allergens = {
                    item.casefold()
                    for item in json.loads(dish["allergens"])
                }

                if allergens.intersection(dish_allergens):
                    continue

                safe_dishes.append({
                    "id": dish["id"],
                    "name": dish["name"],
                    "price": dish["price"],
                    "veg_type": dish["veg_type"],
                    "rating": dish["rating"],
                    "prep_minutes": dish["prep_minutes"],
                })

            if not safe_dishes:
                continue

            results.append({
                "id": restaurant["id"],
                "name": restaurant["name"],
                "city": restaurant["city"],
                "cuisine": restaurant["cuisine"],
                "rating": restaurant["rating"],
                "is_open": bool(restaurant["is_open"]),
                "price_band": restaurant["price_band"],
                "matching_dish_count": len(safe_dishes),
                "lowest_dish_price": min(
                    dish["price"] for dish in safe_dishes
                ),
                "dishes": safe_dishes[:5],
            })

        return results

    finally:
        conn.close()