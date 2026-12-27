import json
import math

from app.database import get_connection


AVERAGE_DELIVERY_SPEED_KMPH = 20

def calculate_distance_km(lat1, lon1, lat2, lon2):
    """
    Calculate straight-line distance between two coordinates
    using the Haversine formula.
    """
    earth_radius_km = 6371

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    latitude_difference = lat2 - lat1
    longitude_difference = lon2 - lon1

    a = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(longitude_difference / 2) ** 2
    )

    central_angle = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a),
    )

    return earth_radius_km * central_angle



def search_restaurants(
    city=None,
    cuisine=None,
    diet="veg",
    allergens=None,
    max_price=None,
    min_rating=None,
    customer_latitude=None,
    customer_longitude=None,
    max_delivery_minutes=None,
    max_spice_level=None,
    restaurant_name=None,
    dish_name=None,
):
    allergens = {
        item.strip().casefold()
        for item in (allergens or [])
    }

    if diet not in {"veg", "jain", "eggetarian", "nonveg"}:
        raise ValueError("Invalid diet")

    if max_spice_level is not None:
        if not 0 <= max_spice_level <= 5:
            raise ValueError("Spice level must be between 0 and 5.")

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

        if restaurant_name and restaurant_name.strip():
            query += " AND LOWER(name) LIKE LOWER(?)"
            params.append(f"%{restaurant_name.strip()}%")

        if min_rating is not None:
            query += " AND rating >= ?"
            params.append(min_rating)

        query += " ORDER BY rating DESC"

        restaurants = conn.execute(query, params).fetchall()

        results = []

        for restaurant in restaurants:

            distance_km = None
            travel_minutes = None

            if (
                customer_latitude is not None
                and customer_longitude is not None
                and restaurant["latitude"] is not None
                and restaurant["longitude"] is not None
            ):
                distance_km = calculate_distance_km(
                    customer_latitude,
                    customer_longitude,
                    restaurant["latitude"],
                    restaurant["longitude"],
                )

                travel_minutes = math.ceil(
                    distance_km / AVERAGE_DELIVERY_SPEED_KMPH * 60
                )

            dish_query = """
                SELECT * FROM dishes
                WHERE restaurant_id = ?
            """
            dish_params = [restaurant["id"]]
            if dish_name and dish_name.strip():
                dish_query += " AND LOWER(name) LIKE LOWER(?)"
                dish_params.append(f"%{dish_name.strip()}%")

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

            if max_spice_level is not None:
                dish_query += " AND spice_level <= ?"
                dish_params.append(max_spice_level)

            dishes = conn.execute(
                dish_query, dish_params
            ).fetchall()

            safe_dishes = []

            for dish in dishes:
                dish_allergens = {
                    item.strip().casefold()
                    for item in json.loads(dish["allergens"])
                }

                if allergens.intersection(dish_allergens):
                    continue

                estimated_delivery_minutes = (
                    dish["prep_minutes"] + travel_minutes
                    if travel_minutes is not None
                    else None
                )

                if max_delivery_minutes is not None:
                    if (
                        estimated_delivery_minutes is None
                        or estimated_delivery_minutes > max_delivery_minutes
                    ):
                        continue

                safe_dishes.append({
                    "id": dish["id"],
                    "name": dish["name"],
                    "price": dish["price"],
                    "veg_type": dish["veg_type"],
                    "spice_level": dish["spice_level"],
                    "rating": dish["rating"],
                    "prep_minutes": dish["prep_minutes"],
                    "estimated_delivery_minutes": estimated_delivery_minutes,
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

                "distance_km": (
                    round(distance_km, 2)
                    if distance_km is not None
                    else None
                ),
                "estimated_delivery_minutes": (
                    min(
                        dish["estimated_delivery_minutes"]
                        for dish in safe_dishes
                        if dish["estimated_delivery_minutes"] is not None
                    )
                    if travel_minutes is not None
                    else None
                ),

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