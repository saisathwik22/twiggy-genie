from app.database import get_connection
from app.order_service import place_order
from datetime import datetime, timezone



CONFIRMATION_MESSAGES = {
    "confirm order",
    "confirm my order",
    "yes confirm order",
}

EXTRA_CONFIRMATION_MESSAGES = {
    "confirm expensive order",
    "confirm order above 2000",
    "confirm order above ₹2000",
}

REJECTION_MESSAGES = {
    "do not place the order",
    "don't place the order",
    "cancel confirmation",
    "cancel checkout",
}


def normalize_message(message):
    return " ".join(
        message.casefold().strip().rstrip(".!?").split()
    )


def save_pending_confirmation(user_id, preview):
    confirmation_id = preview.get("confirmation_id")

    if not confirmation_id:
        raise ValueError("Invalid order preview")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        confirmation = conn.execute(
            """
            SELECT id FROM confirmations
            WHERE id = ? AND user_id = ? AND used = 0
            """,
            (confirmation_id, user_id),
        ).fetchone()

        if not confirmation:
            raise ValueError("Invalid order confirmation")

        # Invalidate the previous pending confirmation token.
        conn.execute(
            """
            UPDATE confirmations
            SET used = 1
            WHERE user_id = ?
              AND id != ?
              AND id IN (
                  SELECT confirmation_id
                  FROM chat_confirmations
                  WHERE user_id = ?
              )
            """,
            (user_id, confirmation_id, user_id),
        )

        conn.execute(
            """
            INSERT INTO chat_confirmations (
                user_id,
                confirmation_id,
                requires_extra_confirmation,
                stage
            )
            VALUES (?, ?, ?, 'AWAITING_CONFIRMATION')
            ON CONFLICT(user_id) DO UPDATE SET
                confirmation_id = excluded.confirmation_id,
                requires_extra_confirmation =
                    excluded.requires_extra_confirmation,
                stage = 'AWAITING_CONFIRMATION',
                created_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                confirmation_id,
                int(preview["requires_extra_confirmation"]),
            ),
        )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_pending_confirmation(user_id):
    conn = get_connection()

    try:
        pending = conn.execute(
            """
            SELECT *
            FROM chat_confirmations
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        return dict(pending) if pending else None

    finally:
        conn.close()


def clear_pending_confirmation(
    user_id,
    confirmation_id=None,
):
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        query = """
            SELECT confirmation_id
            FROM chat_confirmations
            WHERE user_id = ?
        """

        params = [user_id]

        if confirmation_id is not None:
            query += " AND confirmation_id = ?"
            params.append(confirmation_id)

        pending = conn.execute(
            query, params
        ).fetchone()

        if pending:
            conn.execute(
                """
                UPDATE confirmations
                SET used = 1
                WHERE id = ? AND user_id = ?
                """,
                (pending["confirmation_id"], user_id),
            )

            conn.execute(
                """
                DELETE FROM chat_confirmations
                WHERE user_id = ?
                  AND confirmation_id = ?
                """,
                (user_id, pending["confirmation_id"]),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def require_extra_confirmation(user_id, confirmation_id):
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE chat_confirmations
            SET stage = 'AWAITING_EXTRA_CONFIRMATION'
            WHERE user_id = ?
              AND confirmation_id = ?
              AND stage = 'AWAITING_CONFIRMATION'
              AND requires_extra_confirmation = 1
            """,
            (user_id, confirmation_id),
        )

        if cursor.rowcount != 1:
            raise ValueError(
                "Pending confirmation has changed. "
                "Please preview your order again."
            )

        conn.commit()

    finally:
        conn.close()


def validate_pending_confirmation(user_id, confirmation_id):
    conn = get_connection()

    try:
        confirmation = conn.execute(
            """
            SELECT *
            FROM confirmations
            WHERE id = ? AND user_id = ?
            """,
            (confirmation_id, user_id),
        ).fetchone()

        if not confirmation:
            raise ValueError("Invalid order confirmation")

        if confirmation["used"]:
            raise ValueError("This order has already been confirmed")

        expiry = datetime.fromisoformat(
            confirmation["expires_at"]
        )

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) >= expiry:
            raise ValueError(
                "Confirmation has expired. Please preview your order again."
            )

        cart = conn.execute(
            """
            SELECT id, version
            FROM carts
            WHERE user_id = ? AND status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchone()

        if (
            not cart
            or cart["id"] != confirmation["cart_id"]
            or cart["version"] != confirmation["cart_version"]
        ):
            raise ValueError(
                "Your cart has changed. Please preview your order again."
            )

    finally:
        conn.close()


def handle_chat_confirmation(
    user_id,
    message,
    reviewed_confirmation_id=None,
):
    normalized = normalize_message(message)
    if normalized == "yes" and reviewed_confirmation_id:
        normalized = "confirm order"

    if normalized in REJECTION_MESSAGES:
        clear_pending_confirmation(user_id)

        return {
            "response": (
                "Checkout cancelled. Your cart has not been changed."
            ),
            "order_preview": None,
        }

    if (
        normalized not in CONFIRMATION_MESSAGES
        and normalized not in EXTRA_CONFIRMATION_MESSAGES
    ):
        clear_pending_confirmation(user_id)
        return None

    pending = get_pending_confirmation(user_id)

    if not pending:
        return {
            "response": (
                "There is no pending order to confirm. "
                "Please preview your order first."
            ),
            "order_preview": None,
        }

    confirmation_id = pending["confirmation_id"]

    if reviewed_confirmation_id != confirmation_id:
        return {
            "response": (
                "This confirmation does not match your current "
                "order preview. Please preview your order again."
            ),
            "order_preview": None,
        }

    try:
        validate_pending_confirmation(
            user_id,
            confirmation_id,
        )

        if pending["requires_extra_confirmation"]:
            if pending["stage"] == "AWAITING_CONFIRMATION":
                if normalized not in CONFIRMATION_MESSAGES:
                    return {
                        "response": (
                            "Please type 'Confirm order' first."
                        ),
                        "order_preview": None,
                        "retain_confirmation": True,
                    }

                require_extra_confirmation(
                    user_id,
                    confirmation_id,
                )

                return {
                    "response": (
                        "Your order exceeds ₹2,000. "
                        "Please type **Confirm expensive order** "
                        "to provide additional confirmation."
                    ),
                    "order_preview": None,
                    "awaiting_extra_confirmation": True,
                }

            if normalized not in EXTRA_CONFIRMATION_MESSAGES:
                return {
                    "response": (
                        "Additional confirmation is required. "
                        "Please type **Confirm expensive order**."
                    ),
                    "order_preview": None,
                    "awaiting_extra_confirmation": True,
                }

        elif normalized not in CONFIRMATION_MESSAGES:
            return {
                "response": (
                    "Please type 'Confirm order' to place your order."
                ),
                "order_preview": None,
                "retain_confirmation": True,
            }

        order = place_order(
            user_id=user_id,
            confirmation_id=confirmation_id,
            confirm_over_2000=bool(
                pending["requires_extra_confirmation"]
            ),
            require_chat_confirmation=True,
        )

        clear_pending_confirmation(
            user_id,
            confirmation_id,
        )

        return {
            "response": (
                f"Your order #{order['order_id']} has been "
                f"placed successfully!\n\n"
                f"**Total:** ₹{order['total']:.2f}\n\n"
                "You can track your order from Order History."
            ),
            "order_preview": None,
            "order": order,
        }

    except ValueError as error:
        clear_pending_confirmation(
            user_id,
            confirmation_id,
        )

        return {
            "response": str(error),
            "order_preview": None,
        }