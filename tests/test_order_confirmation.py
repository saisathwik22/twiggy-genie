
import json

import pytest

from app import database
from app.order_service import preview_order, place_order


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
