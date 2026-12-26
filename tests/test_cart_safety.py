import json
import pytest

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app import database
from app.cart_service import (
    add_to_cart,
    view_cart,
    update_cart_item,
    remove_cart_item,
)


@pytest.fixture
def cart_test_users(monkeypatch, tmp_path):
    test_db = tmp_path / "cart_safety_test.db"

    monkeypatch.setattr(database, "DATABASE_PATH", test_db)

    database.init_db()

    conn = database.get_connection()

    try:
        users = {}

        for diet in ["veg", "nonveg", "jain", "eggetarian"]:
            cursor = conn.execute(
                """
                INSERT INTO users (
                    email, password_hash, token_hash,
                    name, address, diet, allergens, city, budget
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"{diet}@example.com",
                    "test_hash",
                    f"token_{diet}",
                    f"Test {diet}",
                    "Hyderabad",
                    diet,
                    json.dumps([" Peanut "]),
                    "Hyderabad",
                    500,
                ),
            )

            users[diet] = cursor.lastrowid

        conn.executemany(
            """
            INSERT INTO restaurants (
                id, name, city, is_open
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                ("R1", "Restaurant One", "Hyderabad", 1),
                ("R2", "Restaurant Two", "Hyderabad", 1),
                ("R3", "Closed Restaurant", "Hyderabad", 0),
            ],
        )

        conn.executemany(
            """
            INSERT INTO dishes (
                id, restaurant_id, name, veg_type,
                jain_friendly, allergens, price
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("D_VEG", "R1", "Veg Rice", "veg",
                 1, "[]", 150),

                ("D_NONVEG", "R1", "Chicken Rice", "nonveg",
                 0, "[]", 250),

                ("D_EGG", "R1", "Egg Rice", "egg",
                 0, "[]", 200),

                ("D_NONJAIN", "R1", "Onion Rice", "veg",
                 0, "[]", 150),

                ("D_ALLERGEN", "R1", "Peanut Rice", "veg",
                 1, json.dumps(["PEANUT"]), 180),

                ("D_OTHER", "R2", "Veg Thali", "veg",
                 1, "[]", 200),

                ("D_CLOSED", "R3", "Veg Dosa", "veg",
                 1, "[]", 100),
            ],
        )

        conn.commit()

        return users

    finally:
        conn.close()



def test_vegetarian_rejects_nonveg(cart_test_users):
    user_id = cart_test_users["veg"]

    with pytest.raises(ValueError, match="not vegetarian"):
        add_to_cart(user_id, "D_NONVEG", 1)

    assert view_cart(user_id)["items"] == []


def test_vegetarian_rejects_egg(cart_test_users):
    user_id = cart_test_users["veg"]

    with pytest.raises(ValueError, match="not vegetarian"):
        add_to_cart(user_id, "D_EGG", 1)

    assert view_cart(user_id)["items"] == []


def test_vegetarian_accepts_veg(cart_test_users):
    user_id = cart_test_users["veg"]

    cart = add_to_cart(user_id, "D_VEG", 1)

    assert cart["item_count"] == 1
    assert cart["total"] == 150


def test_jain_rejects_non_jain_dish(cart_test_users):
    user_id = cart_test_users["jain"]

    with pytest.raises(ValueError, match="not Jain-friendly"):
        add_to_cart(user_id, "D_NONJAIN", 1)

    assert view_cart(user_id)["items"] == []


def test_jain_accepts_jain_friendly_dish(cart_test_users):
    user_id = cart_test_users["jain"]

    cart = add_to_cart(user_id, "D_VEG", 1)

    assert cart["item_count"] == 1


def test_eggetarian_rejects_nonveg(cart_test_users):
    user_id = cart_test_users["eggetarian"]

    with pytest.raises(ValueError, match="eggetarian diet"):
        add_to_cart(user_id, "D_NONVEG", 1)

    assert view_cart(user_id)["items"] == []


def test_eggetarian_accepts_egg(cart_test_users):
    user_id = cart_test_users["eggetarian"]

    cart = add_to_cart(user_id, "D_EGG", 1)

    assert cart["item_count"] == 1
    assert cart["total"] == 200


def test_nonveg_accepts_chicken(cart_test_users):
    user_id = cart_test_users["nonveg"]

    cart = add_to_cart(user_id, "D_NONVEG", 1)

    assert cart["item_count"] == 1
    assert cart["total"] == 250


@pytest.mark.parametrize(
    "diet",
    ["veg", "nonveg", "jain", "eggetarian"],
)
def test_allergen_blocked_for_every_diet(cart_test_users, diet):
    user_id = cart_test_users[diet]

    with pytest.raises(ValueError, match="restricted allergen"):
        add_to_cart(user_id, "D_ALLERGEN", 1)

    assert view_cart(user_id)["items"] == []



@pytest.mark.parametrize("quantity", [-1, 0, 21])
def test_invalid_add_quantity(cart_test_users, quantity):
    user_id = cart_test_users["veg"]

    with pytest.raises(ValueError, match="Quantity must be"):
        add_to_cart(user_id, "D_VEG", quantity)

    assert view_cart(user_id)["items"] == []


def test_cumulative_quantity_limit(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 15)

    with pytest.raises(ValueError, match="Maximum quantity"):
        add_to_cart(user_id, "D_VEG", 6)

    assert view_cart(user_id)["item_count"] == 15


def test_maximum_quantity_allowed(cart_test_users):
    user_id = cart_test_users["veg"]

    cart = add_to_cart(user_id, "D_VEG", 20)

    assert cart["item_count"] == 20


def test_closed_restaurant_rejected(cart_test_users):
    user_id = cart_test_users["veg"]

    with pytest.raises(ValueError, match="currently closed"):
        add_to_cart(user_id, "D_CLOSED", 1)

    assert view_cart(user_id)["items"] == []


def test_mixed_restaurant_cart_rejected(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    with pytest.raises(ValueError, match="another restaurant"):
        add_to_cart(user_id, "D_OTHER", 1)

    cart = view_cart(user_id)

    assert cart["item_count"] == 1
    assert cart["items"][0]["dish_id"] == "D_VEG"


def test_switch_restaurant_after_removing_items(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)
    remove_cart_item(user_id, "D_VEG")

    cart = add_to_cart(user_id, "D_OTHER", 1)

    assert cart["item_count"] == 1
    assert cart["items"][0]["restaurant_id"] == "R2"




@pytest.mark.parametrize("quantity", [-1, 0, 21])
def test_invalid_update_quantity(cart_test_users, quantity):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    with pytest.raises(ValueError, match="Quantity must be"):
        update_cart_item(user_id, "D_VEG", quantity)

    assert view_cart(user_id)["item_count"] == 1


def test_update_quantity_success(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    cart = update_cart_item(user_id, "D_VEG", 5)

    assert cart["item_count"] == 5
    assert cart["total"] == 750


def test_update_revalidates_allergens(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE dishes SET allergens = ? WHERE id = ?",
            (json.dumps(["peanut"]), "D_VEG"),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="restricted allergen"):
        update_cart_item(user_id, "D_VEG", 2)

    assert view_cart(user_id)["item_count"] == 1


def test_update_revalidates_diet(cart_test_users):
    user_id = cart_test_users["nonveg"]

    add_to_cart(user_id, "D_NONVEG", 1)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE users SET diet = ? WHERE id = ?",
            ("veg", user_id),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="not vegetarian"):
        update_cart_item(user_id, "D_NONVEG", 2)

    assert view_cart(user_id)["item_count"] == 1


def test_update_rejects_closed_restaurant(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    conn = database.get_connection()

    try:
        conn.execute(
            "UPDATE restaurants SET is_open = 0 WHERE id = ?",
            ("R1",),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="currently closed"):
        update_cart_item(user_id, "D_VEG", 2)

    assert view_cart(user_id)["item_count"] == 1




def test_cart_user_isolation(cart_test_users):
    user_a = cart_test_users["veg"]
    user_b = cart_test_users["nonveg"]

    add_to_cart(user_a, "D_VEG", 2)
    add_to_cart(user_b, "D_NONVEG", 1)

    with pytest.raises(ValueError, match="not found in your cart"):
        update_cart_item(user_b, "D_VEG", 5)

    with pytest.raises(ValueError, match="not found in your cart"):
        remove_cart_item(user_b, "D_VEG")

    assert view_cart(user_a)["item_count"] == 2
    assert view_cart(user_a)["total"] == 300

    assert view_cart(user_b)["item_count"] == 1
    assert view_cart(user_b)["total"] == 250


def test_concurrent_add_preserves_quantity(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 1)

    barrier = Barrier(2)

    def add_item():
        barrier.wait(timeout=5)
        return add_to_cart(user_id, "D_VEG", 1)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(add_item)
        second = executor.submit(add_item)

        first.result(timeout=15)
        second.result(timeout=15)

    assert view_cart(user_id)["item_count"] == 3


def test_concurrent_add_enforces_quantity_limit(cart_test_users):
    user_id = cart_test_users["veg"]

    add_to_cart(user_id, "D_VEG", 19)

    barrier = Barrier(2)

    def add_item():
        barrier.wait(timeout=5)

        try:
            add_to_cart(user_id, "D_VEG", 1)
            return True
        except ValueError as error:
            assert "Maximum quantity" in str(error)
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(add_item)
        second = executor.submit(add_item)

        results = [
            first.result(timeout=15),
            second.result(timeout=15),
        ]

    assert results.count(True) == 1
    assert results.count(False) == 1
    assert view_cart(user_id)["item_count"] == 20