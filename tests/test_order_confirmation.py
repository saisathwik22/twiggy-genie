
import json

import pytest

from app import database
from app.order_service import preview_order, place_order


from app.order_tracking_service import get_order_history


from app.chat_confirmation_service import (
    handle_chat_confirmation,
    save_pending_confirmation,
    get_pending_confirmation,
)

from app.cart_service import update_cart_item

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


from app.order_tracking_service import track_order, cancel_order

@pytest.fixture
def order_test_user(monkeypatch, tmp_path):
    # Use a separate temporary database for each test.
    test_db = tmp_path / "order_test.db"
    monkeypatch.setattr(database, "DATABASE_PATH", test_db)

    database.init_db()

    conn = database.get_connection()

    try:
        conn.execute(
            """
            INSERT INTO users (
                email, password_hash, token_hash,
                name, address, diet, allergens, city, budget
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "test@example.com",
                "test_hash",
                "test_token",
                "Test User",
                "Banjara Hills, Hyderabad",
                "veg",
                json.dumps(["peanut"]),
                "Hyderabad",
                500,
            ),
        )

        user_id = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            ("test@example.com",),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO restaurants (
                id, name, city, is_open
            )
            VALUES (?, ?, ?, ?)
            """,
            ("R_TEST", "Test Restaurant", "Hyderabad", 1),
        )

        conn.execute(
            """
            INSERT INTO dishes (
                id, restaurant_id, name, veg_type,
                jain_friendly, allergens, price
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "D_TEST",
                "R_TEST",
                "Test Paneer Dish",
                "veg",
                1,
                json.dumps([]),
                300,
            ),
        )

        conn.execute(
            "INSERT INTO carts (user_id) VALUES (?)",
            (user_id,),
        )

        cart_id = conn.execute(
            "SELECT id FROM carts WHERE user_id = ?",
            (user_id,),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO cart_items (cart_id, dish_id, quantity)
            VALUES (?, ?, ?)
            """,
            (cart_id, "D_TEST", 1),
        )

        conn.commit()

        return user_id

    finally:
        conn.close()



def test_valid_confirmation_places_order_once(order_test_user):
    preview = preview_order(order_test_user)

    result = place_order(
        user_id=order_test_user,
        confirmation_id=preview["confirmation_id"],
    )

    assert result["status"] == "PLACED"
    assert result["total"] == 300

    # The same confirmation must not work a second time.
    with pytest.raises(ValueError, match="already been used"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )




def test_expired_confirmation_is_rejected(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            """
            UPDATE confirmations
            SET expires_at = ?
            WHERE id = ?
            """,
            (
                "2020-01-01T00:00:00+00:00",
                preview["confirmation_id"],
            ),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="expired"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )



def test_confirmation_cannot_be_used_by_another_user(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            """
            INSERT INTO users (
                email, password_hash, token_hash,
                name, address, diet, allergens, city, budget
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "another@example.com",
                "test_hash_2",
                "test_token_2",
                "Another User",
                "Hyderabad",
                "veg",
                "[]",
                "Hyderabad",
                500,
            ),
        )

        another_user_id = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            ("another@example.com",),
        ).fetchone()["id"]

        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="Invalid confirmation ID"):
        place_order(
            user_id=another_user_id,
            confirmation_id=preview["confirmation_id"],
        )



def test_modified_cart_invalidates_confirmation(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            """
            UPDATE carts
            SET version = version + 1
            WHERE user_id = ?
            """,
            (order_test_user,),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="cart has changed"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )



def test_closed_restaurant_rejects_order(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            """
            UPDATE restaurants
            SET is_open = 0
            WHERE id = ?
            """,
            ("R_TEST",),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="currently closed"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )



def test_orders_above_2000_require_extra_confirmation(order_test_user):
    conn = database.get_connection()

    try:
        conn.execute(
            """
            UPDATE dishes
            SET price = 2501
            WHERE id = ?
            """,
            ("D_TEST",),
        )
        conn.commit()
    finally:
        conn.close()

    preview = preview_order(order_test_user)

    assert preview["requires_extra_confirmation"] is True

    with pytest.raises(ValueError, match="additional confirmation"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    result = place_order(
        user_id=order_test_user,
        confirmation_id=preview["confirmation_id"],
        confirm_over_2000=True,
    )

    assert result["status"] == "PLACED"
    assert result["total"] == 2501



def test_order_history_returns_user_orders(order_test_user):
    user_id = order_test_user

    conn = database.get_connection()

    try:
        conn.execute(
            """
            INSERT INTO orders (
                user_id, status, total, delivery_address
            )
            VALUES (?, ?, ?, ?)
            """,
            (user_id, "PLACED", 300, "Banjara Hills, Hyderabad"),
        )
        conn.commit()
    finally:
        conn.close()

    result = get_order_history(user_id)

    assert len(result["orders"]) == 1
    assert result["orders"][0]["status"] == "PLACED"
    assert result["orders"][0]["total"] == 300


def test_order_history_returns_empty_list(order_test_user):
    result = get_order_history(order_test_user)

    assert result == {"orders": []}


def test_order_history_does_not_expose_other_users_orders(order_test_user):
    user_a_id = order_test_user

    conn = database.get_connection()

    try:
        conn.execute(
            """
            INSERT INTO users (
                email, password_hash, token_hash,
                name, address, diet, allergens, city, budget
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "another@example.com",
                "another_hash",
                "another_token",
                "Another User",
                "Hyderabad",
                "veg",
                json.dumps([]),
                "Hyderabad",
                500,
            ),
        )

        user_b_id = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            ("another@example.com",),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO orders (
                user_id, status, total, delivery_address
            )
            VALUES (?, ?, ?, ?)
            """,
            (user_b_id, "PLACED", 300, "Hyderabad"),
        )

        conn.commit()

    finally:
        conn.close()

    result = get_order_history(user_a_id)

    assert result == {"orders": []}



def test_chat_confirmation_without_preview(order_test_user):
    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
    )

    assert "no pending order" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_confirmation_places_order_once(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        preview["confirmation_id"],
    )

    assert result["order"]["status"] == "PLACED"
    assert result["order"]["total"] == 300
    assert get_pending_confirmation(order_test_user) is None

    duplicate = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        preview["confirmation_id"],
    )

    assert "no pending order" in duplicate["response"].lower()
    assert len(get_order_history(order_test_user)["orders"]) == 1


def test_chat_cancelled_token_cannot_place_order(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Cancel checkout",
        preview["confirmation_id"],
    )

    assert "checkout cancelled" in result["response"].lower()
    assert get_pending_confirmation(order_test_user) is None

    with pytest.raises(ValueError, match="already been used"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []


def test_chat_rejects_incorrect_confirmation_id(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        "incorrect-confirmation-id",
    )

    assert "does not match" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_modified_cart_invalidates_confirmation(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    update_cart_item(
        user_id=order_test_user,
        dish_id="D_TEST",
        quantity=2,
    )

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        preview["confirmation_id"],
    )

    assert "cart has changed" in result["response"].lower()
    assert get_pending_confirmation(order_test_user) is None
    assert get_order_history(order_test_user)["orders"] == []




def test_chat_expensive_order_requires_two_confirmations(order_test_user):
    update_cart_item(
        user_id=order_test_user,
        dish_id="D_TEST",
        quantity=8,
    )

    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    confirmation_id = preview["confirmation_id"]

    assert preview["total"] == 2400
    assert preview["requires_extra_confirmation"] is True

    # Additional approval cannot come before first approval.
    premature = handle_chat_confirmation(
        order_test_user,
        "Confirm expensive order",
        confirmation_id,
    )

    assert "order" not in premature
    assert premature["retain_confirmation"] is True
    assert get_order_history(order_test_user)["orders"] == []

    first = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        confirmation_id,
    )

    assert first["awaiting_extra_confirmation"] is True
    assert get_order_history(order_test_user)["orders"] == []

    # Repeating the first approval must not place the order.
    repeated = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        confirmation_id,
    )

    assert repeated["awaiting_extra_confirmation"] is True
    assert get_order_history(order_test_user)["orders"] == []

    final = handle_chat_confirmation(
        order_test_user,
        "Confirm expensive order",
        confirmation_id,
    )

    assert final["order"]["status"] == "PLACED"
    assert final["order"]["total"] == 2400
    assert get_pending_confirmation(order_test_user) is None
    assert len(get_order_history(order_test_user)["orders"]) == 1


def test_chat_expired_confirmation_is_rejected(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    conn = database.get_connection()

    try:
        conn.execute(
            """
            UPDATE confirmations
            SET expires_at = ?
            WHERE id = ?
            """,
            (
                "2020-01-01T00:00:00+00:00",
                preview["confirmation_id"],
            ),
        )
        conn.commit()
    finally:
        conn.close()

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        preview["confirmation_id"],
    )

    assert "expired" in result["response"].lower()
    assert get_pending_confirmation(order_test_user) is None
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_missing_confirmation_id_is_rejected(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
    )

    assert "does not match" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_unrelated_message_invalidates_confirmation(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Show me some restaurants",
        preview["confirmation_id"],
    )

    assert result is None
    assert get_pending_confirmation(order_test_user) is None

    with pytest.raises(ValueError, match="already been used"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []




def test_chat_rejects_replaced_preview(order_test_user):
    first_preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, first_preview)

    second_preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, second_preview)

    assert (
        first_preview["confirmation_id"]
        != second_preview["confirmation_id"]
    )

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        first_preview["confirmation_id"],
    )

    assert "does not match" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []

    pending = get_pending_confirmation(order_test_user)

    assert (
        pending["confirmation_id"]
        == second_preview["confirmation_id"]
    )

    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        second_preview["confirmation_id"],
    )

    assert result["order"]["status"] == "PLACED"
    assert len(get_order_history(order_test_user)["orders"]) == 1




def test_replaced_chat_token_cannot_place_order(order_test_user):
    first_preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, first_preview)

    second_preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, second_preview)

    # The replaced token must not work through direct order placement.
    with pytest.raises(ValueError, match="already been used"):
        place_order(
            user_id=order_test_user,
            confirmation_id=first_preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []

    # The latest confirmation must remain valid.
    result = handle_chat_confirmation(
        order_test_user,
        "Confirm order",
        second_preview["confirmation_id"],
    )

    assert result["order"]["status"] == "PLACED"
    assert len(get_order_history(order_test_user)["orders"]) == 1



def test_concurrent_chat_confirmation_places_only_one_order(
    order_test_user,
):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    confirmation_id = preview["confirmation_id"]
    barrier = Barrier(2)

    def confirm():
        barrier.wait(timeout=5)

        return handle_chat_confirmation(
            order_test_user,
            "Confirm order",
            confirmation_id,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(confirm)
        second = executor.submit(confirm)

        results = [
            first.result(timeout=15),
            second.result(timeout=15),
        ]

    successful_orders = [
        result for result in results
        if "order" in result
    ]

    assert len(successful_orders) == 1

    assert len(
        get_order_history(order_test_user)["orders"]
    ) == 1

    assert get_pending_confirmation(order_test_user) is None


def test_order_revalidates_allergens(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE dishes SET allergens = ? WHERE id = ?",
            (json.dumps(["peanut"]), "D_TEST"),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="restricted allergen"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []


def test_order_revalidates_diet(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE dishes SET veg_type = ? WHERE id = ?",
            ("nonveg", "D_TEST"),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="not vegetarian"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []


def test_preview_rejects_blank_address(order_test_user):
    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE users SET address = ? WHERE id = ?",
            ("   ", order_test_user),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="delivery address"):
        preview_order(order_test_user)


def test_order_revalidates_delivery_address(order_test_user):
    preview = preview_order(order_test_user)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE users SET address = ? WHERE id = ?",
            ("", order_test_user),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="delivery address"):
        place_order(
            user_id=order_test_user,
            confirmation_id=preview["confirmation_id"],
        )

    assert get_order_history(order_test_user)["orders"] == []


def test_other_user_cannot_track_order(order_test_user):
    user_id = order_test_user

    preview = preview_order(user_id=user_id)

    order = place_order(
        user_id=user_id,
        confirmation_id=preview["confirmation_id"],
    )

    order_id = order["order_id"]

    # Verify the owner can track the order.
    result = track_order(
        user_id=user_id,
        order_id=order_id,
    )

    assert result["order_id"] == order_id

    # Another user must not access it.
    with pytest.raises(ValueError, match="Order not found"):
        track_order(
            user_id=user_id + 1,
            order_id=order_id,
        )


def test_other_user_cannot_cancel_order(order_test_user):
    user_id = order_test_user

    preview = preview_order(user_id=user_id)

    order = place_order(
        user_id=user_id,
        confirmation_id=preview["confirmation_id"],
    )

    order_id = order["order_id"]

    # Another user attempts cancellation.
    with pytest.raises(ValueError, match="Order not found"):
        cancel_order(
            user_id=user_id + 1,
            order_id=order_id,
        )

    # Verify the order remains unchanged.
    result = track_order(
        user_id=user_id,
        order_id=order_id,
    )

    assert result["status"] == "PLACED"

    # Verify the actual owner can cancel it.
    cancelled = cancel_order(
        user_id=user_id,
        order_id=order_id,
    )

    assert cancelled["status"] == "CANCELLED"




def test_chat_yes_places_order_once(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    confirmation_id = preview["confirmation_id"]

    result = handle_chat_confirmation(
        order_test_user,
        "Yes",
        confirmation_id,
    )

    assert result["order"]["status"] == "PLACED"
    assert result["order"]["total"] == 300
    assert get_pending_confirmation(order_test_user) is None

    duplicate = handle_chat_confirmation(
        order_test_user,
        "Yes",
        confirmation_id,
    )

    assert "order" not in duplicate
    assert len(get_order_history(order_test_user)["orders"]) == 1


def test_chat_yes_without_preview_is_conversational(order_test_user):
    result = handle_chat_confirmation(
        order_test_user,
        "Yes",
    )

    assert result is None
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_yes_with_incorrect_confirmation_id(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Yes",
        "incorrect-confirmation-id",
    )

    assert "does not match" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_yes_requires_reviewed_confirmation_id(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    result = handle_chat_confirmation(
        order_test_user,
        "Yes",
    )

    assert result is None
    assert get_pending_confirmation(order_test_user) is None
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_yes_rejects_modified_cart(order_test_user):
    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    update_cart_item(
        user_id=order_test_user,
        dish_id="D_TEST",
        quantity=2,
    )

    result = handle_chat_confirmation(
        order_test_user,
        "Yes",
        preview["confirmation_id"],
    )

    assert "cart has changed" in result["response"].lower()
    assert get_order_history(order_test_user)["orders"] == []


def test_chat_repeated_yes_cannot_confirm_expensive_order(
    order_test_user,
):
    update_cart_item(
        user_id=order_test_user,
        dish_id="D_TEST",
        quantity=8,
    )

    preview = preview_order(order_test_user)
    save_pending_confirmation(order_test_user, preview)

    confirmation_id = preview["confirmation_id"]

    assert preview["total"] == 2400

    first = handle_chat_confirmation(
        order_test_user,
        "Yes",
        confirmation_id,
    )

    assert first["awaiting_extra_confirmation"] is True
    assert get_order_history(order_test_user)["orders"] == []

    repeated = handle_chat_confirmation(
        order_test_user,
        "Yes",
        confirmation_id,
    )

    assert repeated["awaiting_extra_confirmation"] is True
    assert get_order_history(order_test_user)["orders"] == []

    final = handle_chat_confirmation(
        order_test_user,
        "Confirm expensive order",
        confirmation_id,
    )

    assert final["order"]["status"] == "PLACED"
    assert final["order"]["total"] == 2400
    assert len(get_order_history(order_test_user)["orders"]) == 1
