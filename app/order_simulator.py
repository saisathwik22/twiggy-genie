import asyncio

from app.database import get_connection
from app.order_tracking_service import advance_order_status


SIMULATOR_INTERVAL_SECONDS = 5
STATUS_DELAY_SECONDS = 10

ACTIVE_STATUSES = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
)


async def run_order_simulator():
    while True:
        conn = get_connection()

        try:
            placeholders = ",".join(
                "?" for _ in ACTIVE_STATUSES
            )

            orders = conn.execute(
                f"""
                SELECT id, user_id
                FROM orders
                WHERE status IN ({placeholders})
                AND datetime(status_updated_at) <=
                    datetime('now', ?)
                """,
                (
                    *ACTIVE_STATUSES,
                    f"-{STATUS_DELAY_SECONDS} seconds",
                ),
            ).fetchall()

        finally:
            conn.close()

        for order in orders:
            try:
                advance_order_status(
                    user_id=order["user_id"],
                    order_id=order["id"],
                )
            except ValueError:
                continue

        await asyncio.sleep(SIMULATOR_INTERVAL_SECONDS)