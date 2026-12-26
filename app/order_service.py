
import json
import secrets
from datetime import datetime, timedelta, timezone

from app.database import get_connection
from app.cart_service import check_diet_and_allergens


CONFIRMATION_EXPIRY_MINUTES = 10
EXTRA_CONFIRMATION_THRESHOLD = 2000


def _get_cart_details(conn, user_id):
    cart = conn.execute(
        """
        SELECT * FROM carts
        WHERE user_id = ? AND status = 'ACTIVE'
        """,
        (user_id,),
    ).fetchone()

    if not cart:
        raise ValueError("Your cart is empty")

    rows = conn.execute(
        """
        SELECT d.*, ci.quantity,
               r.name AS restaurant_name,
               r.is_open
        FROM cart_items ci
        JOIN dishes d ON d.id = ci.dish_id
        JOIN restaurants r ON r.id = d.restaurant_id
        WHERE ci.cart_id = ?
        """,
        (cart["id"],),
    ).fetchall()

    if not rows:
        raise ValueError("Your cart is empty")

    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if not user:
        raise ValueError("User not found")

    total = 0
    items = []

    for dish in rows:
        if not dish["is_open"]:
            raise ValueError(
                f"Restaurant for {dish['name']} is currently closed"
            )

        check_diet_and_allergens(dish, user)

        subtotal = dish["price"] * dish["quantity"]
        total += subtotal

        items.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "quantity": dish["quantity"],
            "unit_price": dish["price"],
            "subtotal": subtotal,
        })

    return user, cart, items, total


def preview_order(user_id):
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        user, cart, items, total = _get_cart_details(conn, user_id)

        if not user["address"] or not user["address"].strip():
            raise ValueError(
                "Please add a delivery address before placing an order"
            )

        confirmation_id = secrets.token_urlsafe(32)

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=CONFIRMATION_EXPIRY_MINUTES)
        ).isoformat()

        conn.execute(
            """
            INSERT INTO confirmations (
                id, user_id, cart_id, cart_version, expires_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                confirmation_id,
                user_id,
                cart["id"],
                cart["version"],
                expires_at,
            ),
        )

        conn.commit()

        return {
            "status": "PREVIEW",
            "cart_id": cart["id"],
            "cart_version": cart["version"],
            "items": items,
            "total": round(total, 2),
            "budget": user["budget"],
            "over_budget": total > user["budget"],
            "requires_extra_confirmation": (
                total > EXTRA_CONFIRMATION_THRESHOLD
            ),
            "confirmation_id": confirmation_id,
            "expires_in_minutes": CONFIRMATION_EXPIRY_MINUTES,
            "message": (
                "Review your order and explicitly confirm before placing it."
            ),
        }

    finally:
        conn.close()


def place_order(
    user_id,
    confirmation_id,
    confirm_over_2000=False,
    require_chat_confirmation=False,
):
    if not confirmation_id:
        raise ValueError("A valid confirmation ID is required")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        if require_chat_confirmation:
            pending = conn.execute(
                """
                SELECT *
                FROM chat_confirmations
                WHERE user_id = ?
                  AND confirmation_id = ?
                """,
                (user_id, confirmation_id),
            ).fetchone()

            if not pending:
                raise ValueError(
                    "Pending confirmation has changed. "
                    "Please preview your order again."
                )

            if pending["requires_extra_confirmation"]:
                if (
                    pending["stage"]
                    != "AWAITING_EXTRA_CONFIRMATION"
                    or not confirm_over_2000
                ):
                    raise ValueError(
                        "Additional confirmation is required."
                    )

        confirmation = conn.execute(
            """
            SELECT * FROM confirmations
            WHERE id = ? AND user_id = ?
            """,
            (confirmation_id, user_id),
        ).fetchone()

        if not confirmation:
            raise ValueError("Invalid confirmation ID")

        if confirmation["used"]:
            raise ValueError("This confirmation ID has already been used")

        expiry = datetime.fromisoformat(confirmation["expires_at"])

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) >= expiry:
            raise ValueError("Confirmation has expired. Preview your order again")

        user, cart, items, total = _get_cart_details(conn, user_id)

        if not user["address"] or not user["address"].strip():
            raise ValueError(
                "Please add a delivery address before placing an order"
            )

        if cart["id"] != confirmation["cart_id"]:
            raise ValueError("Your cart has changed. Preview your order again")

        if cart["version"] != confirmation["cart_version"]:
            raise ValueError("Your cart has changed. Preview your order again")

        if total > EXTRA_CONFIRMATION_THRESHOLD and not confirm_over_2000:
            raise ValueError(
                "Order exceeds Rs. 2000. Explicit additional confirmation is required."
            )

        cursor = conn.execute(
            """
            INSERT INTO orders (
                user_id,
                status,
                total,
                delivery_address,
                status_updated_at
            )
            VALUES (?, 'PLACED', ?, ?, CURRENT_TIMESTAMP)
            """,
            (user_id, total, user["address"]),
        )

        order_id = cursor.lastrowid

        for item in items:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, dish_id, dish_name, quantity, unit_price
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["dish_id"],
                    item["dish_name"],
                    item["quantity"],
                    item["unit_price"],
                ),
            )

        conn.execute(
            """
            UPDATE confirmations
            SET used = 1
            WHERE id = ?
            """,
            (confirmation_id,),
        )

        conn.execute(
            """
            UPDATE carts
            SET status = 'ORDERED',
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (cart["id"],),
        )

        conn.commit()

        return {
            "status": "PLACED",
            "order_id": order_id,
            "total": round(total, 2),
            "delivery_address": user["address"],
            "message": "Your order has been placed successfully.",
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
