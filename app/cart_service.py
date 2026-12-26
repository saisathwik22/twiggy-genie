import json

from app.database import get_connection


def check_diet_and_allergens(dish, user):
    diet = user["diet"]
    blocked_allergens = {
        item.strip().casefold()
        for item in json.loads(user["allergens"])
    }

    if diet == "veg" and dish["veg_type"] != "veg":
        raise ValueError("This dish is not vegetarian")

    if diet == "eggetarian":
        if dish["veg_type"] not in {"veg", "egg"}:
            raise ValueError("This dish is not allowed for an eggetarian diet")

    if diet == "jain":
        if dish["veg_type"] != "veg" or not dish["jain_friendly"]:
            raise ValueError("This dish is not Jain-friendly")

    dish_allergens = {
        item.strip().casefold()
        for item in json.loads(dish["allergens"])
    }

    unsafe = blocked_allergens.intersection(dish_allergens)

    if unsafe:
        raise ValueError(
            "Dish contains restricted allergen(s): "
            + ", ".join(sorted(unsafe))
        )


def add_to_cart(user_id, dish_id, quantity):
    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

        if not user:
            raise ValueError("User not found")

        dish = conn.execute(
            """
            SELECT d.*, r.name AS restaurant_name,
                   r.is_open, r.id AS restaurant_id
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE d.id = ?
            """,
            (dish_id,),
        ).fetchone()

        if not dish:
            raise ValueError("Dish not found")

        if not dish["is_open"]:
            raise ValueError("This restaurant is currently closed")

        check_diet_and_allergens(dish, user)

        cart = conn.execute(
            """
            SELECT * FROM carts
            WHERE user_id = ? AND status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchone()

        if not cart:
            cursor = conn.execute(
                """
                INSERT INTO carts (user_id, status)
                VALUES (?, 'ACTIVE')
                """,
                (user_id,),
            )
            cart_id = cursor.lastrowid
        else:
            cart_id = cart["id"]

            existing_restaurant = conn.execute(
                """
                SELECT DISTINCT d.restaurant_id
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                WHERE ci.cart_id = ?
                """,
                (cart_id,),
            ).fetchone()

            if (
                existing_restaurant
                and existing_restaurant["restaurant_id"]
                != dish["restaurant_id"]
            ):
                raise ValueError(
                    "Your cart already contains dishes from another restaurant. "
                    "Clear your cart before switching restaurants."
                )

        existing_item = conn.execute(
            """
            SELECT id, quantity
            FROM cart_items
            WHERE cart_id = ? AND dish_id = ?
            """,
            (cart_id, dish_id),
        ).fetchone()

        if existing_item:
            new_quantity = existing_item["quantity"] + quantity

            if new_quantity > 20:
                raise ValueError("Maximum quantity per dish is 20")

            conn.execute(
                """
                UPDATE cart_items
                SET quantity = ?
                WHERE id = ?
                """,
                (new_quantity, existing_item["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO cart_items (cart_id, dish_id, quantity)
                VALUES (?, ?, ?)
                """,
                (cart_id, dish_id, quantity),
            )

        conn.execute(
            """
            UPDATE carts
            SET version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (cart_id,),
        )

        conn.commit()

        return view_cart(user_id)

    finally:
        conn.close()


def view_cart(user_id):
    conn = get_connection()

    try:
        cart = conn.execute(
            """
            SELECT id, version, created_at, updated_at
            FROM carts
            WHERE user_id = ? AND status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchone()

        if not cart:
            return {
                "cart_id": None,
                "version": None,
                "items": [],
                "item_count": 0,
                "total": 0,
            }

        rows = conn.execute(
            """
            SELECT
                d.id AS dish_id,
                d.name AS dish_name,
                d.price,
                d.restaurant_id,
                r.name AS restaurant_name,
                ci.quantity
            FROM cart_items ci
            JOIN dishes d ON d.id = ci.dish_id
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE ci.cart_id = ?
            ORDER BY d.name
            """,
            (cart["id"],),
        ).fetchall()

        items = []

        for row in rows:
            items.append({
                "dish_id": row["dish_id"],
                "dish_name": row["dish_name"],
                "restaurant_id": row["restaurant_id"],
                "restaurant_name": row["restaurant_name"],
                "unit_price": row["price"],
                "quantity": row["quantity"],
                "subtotal": row["price"] * row["quantity"],
            })

        total = sum(item["subtotal"] for item in items)

        return {
            "cart_id": cart["id"],
            "version": cart["version"],
            "items": items,
            "item_count": sum(item["quantity"] for item in items),
            "total": total,
        }

    finally:
        conn.close()




def update_cart_item(user_id, dish_id, quantity):
    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        cart = conn.execute(
            """
            SELECT id FROM carts
            WHERE user_id = ? AND status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchone()

        if not cart:
            raise ValueError("Active cart not found")

        item = conn.execute(
            """
            SELECT id FROM cart_items
            WHERE cart_id = ? AND dish_id = ?
            """,
            (cart["id"], dish_id),
        ).fetchone()

        if not item:
            raise ValueError("Dish not found in your cart")

        user = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

        if not user:
            raise ValueError("User not found")

        dish = conn.execute(
            """
            SELECT d.*, r.is_open
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE d.id = ?
            """,
            (dish_id,),
        ).fetchone()

        if not dish:
            raise ValueError("Dish not found")

        if not dish["is_open"]:
            raise ValueError("This restaurant is currently closed")

        check_diet_and_allergens(dish, user)

        conn.execute(
            """
            UPDATE cart_items
            SET quantity = ?
            WHERE id = ?
            """,
            (quantity, item["id"]),
        )

        conn.execute(
            """
            UPDATE carts
            SET version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (cart["id"],),
        )

        conn.commit()

        return view_cart(user_id)

    finally:
        conn.close()


def remove_cart_item(user_id, dish_id):
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        cart = conn.execute(
            """
            SELECT id FROM carts
            WHERE user_id = ? AND status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchone()

        if not cart:
            raise ValueError("Active cart not found")

        cursor = conn.execute(
            """
            DELETE FROM cart_items
            WHERE cart_id = ? AND dish_id = ?
            """,
            (cart["id"], dish_id),
        )

        if cursor.rowcount == 0:
            raise ValueError("Dish not found in your cart")

        conn.execute(
            """
            UPDATE carts
            SET version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (cart["id"],),
        )

        conn.commit()

        return view_cart(user_id)

    finally:
        conn.close()
