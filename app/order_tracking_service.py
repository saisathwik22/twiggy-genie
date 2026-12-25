
from app.database import get_connection


ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]


def track_order(user_id, order_id):
    conn = get_connection()

    try:
        order = conn.execute(
            """
            SELECT id, status, total, delivery_address, created_at
            FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user_id),
        ).fetchone()

        if not order:
            raise ValueError("Order not found")

        rows = conn.execute(
            """
            SELECT dish_id, dish_name, quantity, unit_price
            FROM order_items
            WHERE order_id = ?
            ORDER BY id
            """,
            (order_id,),
        ).fetchall()

        items = [
            {
                "dish_id": row["dish_id"],
                "dish_name": row["dish_name"],
                "quantity": row["quantity"],
                "unit_price": row["unit_price"],
                "subtotal": row["quantity"] * row["unit_price"],
            }
            for row in rows
        ]

        return {
            "order_id": order["id"],
            "status": order["status"],
            "total": order["total"],
            "delivery_address": order["delivery_address"],
            "created_at": order["created_at"],
            "items": items,
        }

    finally:
        conn.close()


def cancel_order(user_id, order_id):
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute(
            """
            SELECT id, status
            FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user_id),
        ).fetchone()

        if not order:
            raise ValueError("Order not found")

        if order["status"] not in {"PLACED", "ACCEPTED"}:
            raise ValueError(
                "Order cannot be cancelled after preparation has started"
            )

        conn.execute(
            """
            UPDATE orders
            SET status = 'CANCELLED',
                status_updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user_id),
        )

        conn.commit()

        return {
            "order_id": order_id,
            "status": "CANCELLED",
            "message": "Your order has been cancelled successfully.",
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def advance_order_status(user_id, order_id):
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute(
            """
            SELECT id, status
            FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user_id),
        ).fetchone()

        if not order:
            raise ValueError("Order not found")

        current_status = order["status"]

        if current_status not in ORDER_STATUSES:
            raise ValueError(
                f"Cannot advance an order with status {current_status}"
            )

        current_index = ORDER_STATUSES.index(current_status)

        if current_index == len(ORDER_STATUSES) - 1:
            raise ValueError("Order has already been delivered")

        next_status = ORDER_STATUSES[current_index + 1]

        conn.execute(
            """
            UPDATE orders
            SET status = ?,
                status_updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (next_status, order_id, user_id),
        )

        conn.commit()

        return {
            "order_id": order_id,
            "previous_status": current_status,
            "status": next_status,
            "message": f"Order status updated to {next_status}",
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def get_order_history(user_id):
    conn = get_connection()

    try:
        orders = conn.execute(
            """
            SELECT id, status, total, delivery_address, created_at
            FROM orders
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()

        history = []

        for order in orders:
            rows = conn.execute(
                """
                SELECT dish_id, dish_name, quantity, unit_price
                FROM order_items
                WHERE order_id = ?
                ORDER BY id
                """,
                (order["id"],),
            ).fetchall()

            items = [
                {
                    "dish_id": row["dish_id"],
                    "dish_name": row["dish_name"],
                    "quantity": row["quantity"],
                    "unit_price": row["unit_price"],
                    "subtotal": row["quantity"] * row["unit_price"],
                }
                for row in rows
            ]

            history.append({
                "order_id": order["id"],
                "status": order["status"],
                "total": order["total"],
                "delivery_address": order["delivery_address"],
                "created_at": order["created_at"],
                "items": items,
            })

        return {"orders": history}

    finally:
        conn.close()